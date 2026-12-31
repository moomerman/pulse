// Plays what `Sounds` in ../src/pulse/sound.blood has written down, on the system's own sound device. The browser's side is
// `Speaker` in ../web/host.js: the two carry out the same commands in the same way, so change both together.
//
// Nothing is decided here. Which voice plays, how loud, and what it takes the place of has been settled in Blood by then.
//
// tools/fetch_native.sh builds this, with miniaudio (public domain or MIT-0) in it, as libpulse_audio.a. The device asks for
// sound on a thread of its own, so that a frame that takes long does not interrupt it. `lock` is between that thread and the
// game's, and is only ever held for moments: files are decoded, and memory is given back, without it.
#define MINIAUDIO_IMPLEMENTATION
#define MA_API static
#define MA_NO_ENCODING
#define MA_NO_GENERATION
#define MA_NO_ENGINE
#define MA_NO_NODE_GRAPH
#define MA_NO_RESOURCE_MANAGER
#include "miniaudio.h"

#include <math.h>
#include <stdlib.h>
#include <string.h>

// `SoundCommand` in ../src/pulse/internal/audio.blood.
typedef struct {
    uint32_t op, slot, voice, group;
    uint32_t first_byte, byte_count, channels, rate;
    float volume, pan, speed, begin, end, loop_from, loop_to, fade;
} Command;
enum { CREATE, DESTROY, PLAY, STOP, CHANGE, GROUP };

#define VOICES 128
#define GROUPS 3
#define NO_SLOT 0xffffffffu
// Seconds in which a loudness changes, so that it does not click.
#define SMOOTH 0.008f

typedef struct Sample {
    struct Sample *next;
    struct Audio *audio;
    uint32_t slot;
    uint64_t hash;
    // The file, until it is decoded.
    uint8_t *file;
    size_t file_bytes;
    int16_t *frames; // interleaved
    uint64_t count;
    uint32_t channels, rate;
    int ready;   // `frames` are there, or never will be
    int dropped; // nobody wants it: whoever decodes it frees it
    int users;   // voices
} Sample;

typedef struct {
    Sample *sample; // NULL if the voice is free
    uint32_t id, group;
    float begin; // seconds
    double at;   // in frames of the sample; below 0 until it has begun
    float speed, volume, volume_to, pan, pan_to;
    float fade, fade_step; // from 0 to 1 and back, and by how much for each frame of the device
    float end, loop_from, loop_to; // seconds
} Voice;

typedef struct Audio {
    ma_device device;
    int has_device;
    uint32_t rate;
    ma_spinlock lock;
    Sample *samples;
    Voice voices[VOICES];
    float groups[GROUPS], groups_to[GROUPS], group_step[GROUPS];
    int paused;
    float running; // 0 when it is paused, and between when it is about to be
    volatile ma_uint32 decoding;
} Audio;

static float toward(float x, float to, float step) { return x < to ? fminf(x + step, to) : fmaxf(x - step, to); }

// Above 0.8 it bends, and never goes past 1. host.js has the same curve.
static float soften(float x) {
    float a = fabsf(x);
    return a <= 0.8f ? x : copysignf(0.8f + 0.2f * tanhf((a - 0.8f) / 0.2f), x);
}

static void free_sample(Sample *s) {
    free(s->file);
    ma_free(s->frames, NULL);
    free(s);
}

// `lock` is held. What is not needed any more goes into `garbage`.
static void release_if_unused(Audio *a, Sample *s, Sample **garbage) {
    if (!s->dropped || s->users > 0 || !s->ready) return;
    for (Sample **p = &a->samples; *p; p = &(*p)->next) {
        if (*p != s) continue;
        *p = s->next;
        s->next = *garbage;
        *garbage = s;
        return;
    }
}

static void free_all(Sample *garbage) {
    while (garbage) {
        Sample *next = garbage->next;
        free_sample(garbage);
        garbage = next;
    }
}

// Adds one voice to `out`, stereo. False if it is over.
static int mix_voice(Audio *a, Voice *v, float *out, uint32_t count, const float *groups, const float *running) {
    const Sample *s = v->sample;
    if (!s->ready) return 1; // It begins as soon as it is there.
    if (s->count == 0) return 0;
    double end = v->end > 0 ? fmin((double)v->end * s->rate, (double)s->count) : (double)s->count;
    double loop_to = fmin((double)v->loop_to * s->rate, (double)s->count), loop_from = (double)v->loop_from * s->rate;
    int loops = loop_to - loop_from >= 1;
    if (loops) end = loop_to;
    if (v->at < 0) v->at = (double)v->begin * s->rate;
    double step = (double)v->speed * s->rate / a->rate;
    float smooth = 1 / (SMOOTH * a->rate);
    for (uint32_t i = 0; i < count; i++) {
        if (running[i] <= 0) continue;
        if (v->at >= end) {
            if (!loops) return 0;
            v->at = loop_from + fmod(v->at - loop_from, loop_to - loop_from);
        }
        v->fade += v->fade_step;
        if (v->fade >= 1) v->fade = 1;
        if (v->fade <= 0 && v->fade_step < 0) return 0;
        v->volume = toward(v->volume, v->volume_to, smooth);
        v->pan = toward(v->pan, v->pan_to, 2 * smooth);
        uint64_t k = (uint64_t)v->at, next = k + 1;
        if (next >= end) next = loops ? (uint64_t)loop_from : k;
        if (next >= s->count) next = k;
        float t = (float)(v->at - (double)k), gain = v->volume * v->fade * groups[i * GROUPS + v->group] * running[i] / 32768;
        const int16_t *p = s->frames + k * s->channels, *q = s->frames + next * s->channels;
        float left = p[0] + (q[0] - p[0]) * t;
        float right = s->channels > 1 ? p[1] + (q[1] - p[1]) * t : left;
        out[2 * i] += left * gain * fminf(1, 1 - v->pan);
        out[2 * i + 1] += right * gain * fminf(1, 1 + v->pan);
        v->at += step;
    }
    return 1;
}

static void mix(Audio *a, float *out, uint32_t frames) {
    Sample *garbage = NULL;
    memset(out, 0, frames * 2 * sizeof(float));
    float smooth = 1 / (SMOOTH * a->rate);
    while (frames > 0) {
#define BLOCK 256u
        uint32_t n = frames < BLOCK ? frames : BLOCK;
        float groups[BLOCK * GROUPS], running[BLOCK];
        ma_spinlock_lock(&a->lock);
        for (uint32_t i = 0; i < n; i++) {
            running[i] = a->running = toward(a->running, a->paused ? 0 : 1, smooth);
            for (int g = 0; g < GROUPS; g++) groups[i * GROUPS + g] = a->groups[g] = toward(a->groups[g], a->groups_to[g], a->group_step[g]);
        }
        for (int i = 0; i < VOICES; i++) {
            Voice *v = &a->voices[i];
            if (!v->sample || mix_voice(a, v, out, n, groups, running)) continue;
            v->sample->users--;
            release_if_unused(a, v->sample, &garbage);
            v->sample = NULL;
        }
        ma_spinlock_unlock(&a->lock);
        for (uint32_t i = 0; i < 2 * n; i++) out[i] = soften(out[i]);
        out += 2 * n;
        frames -= n;
    }
    // Rare: only when a sound that is still heard has been destroyed.
    free_all(garbage);
}

static void on_device(ma_device *device, void *out, const void *in, ma_uint32 frames) {
    (void)in;
    mix(device->pUserData, out, frames);
}

static void decode(Sample *s) {
    ma_decoder_config config = ma_decoder_config_init(ma_format_s16, 0, 0);
    ma_uint64 count = 0;
    void *frames = NULL;
    ma_result result = ma_decode_memory(s->file, s->file_bytes, &config, &count, &frames);
    if (result == MA_SUCCESS && config.channels > 2) {
        ma_free(frames, NULL);
        frames = NULL;
        config = ma_decoder_config_init(ma_format_s16, 2, config.sampleRate);
        result = ma_decode_memory(s->file, s->file_bytes, &config, &count, &frames);
    }
    Audio *a = s->audio;
    Sample *garbage = NULL;
    uint8_t *file = s->file;
    ma_spinlock_lock(&a->lock);
    s->file = NULL;
    if (result == MA_SUCCESS) {
        s->frames = frames;
        s->count = count;
        s->channels = config.channels;
        s->rate = config.sampleRate;
    }
    s->ready = 1;
    release_if_unused(a, s, &garbage);
    ma_spinlock_unlock(&a->lock);
    free(file);
    free_all(garbage);
}

static ma_thread_result MA_THREADCALL decode_thread(void *sample) {
    Audio *a = ((Sample *)sample)->audio;
    decode(sample);
    ma_atomic_fetch_sub_32(&a->decoding, 1);
    return (ma_thread_result)0;
}

static void decode_apart(Sample *s) {
    Audio *a = s->audio;
    ma_atomic_fetch_add_32(&a->decoding, 1);
#ifdef MA_WIN32
    HANDLE thread = CreateThread(NULL, 0, decode_thread, s, 0, NULL);
    if (thread) { CloseHandle(thread); return; }
#else
    pthread_t thread;
    if (pthread_create(&thread, NULL, decode_thread, s) == 0) { pthread_detach(thread); return; }
#endif
    ma_atomic_fetch_sub_32(&a->decoding, 1);
    decode(s);
}

static void wait_for_decoders(Audio *a) { while (ma_atomic_load_32(&a->decoding) > 0) ma_sleep(1); }

static uint64_t hash_of(const uint8_t *bytes, size_t n, uint64_t h) {
    h ^= 0xcbf29ce484222325u;
    for (size_t i = 0; i < n; i++) h = (h ^ bytes[i]) * 0x100000001b3u;
    return h;
}

// `lock` is held.
static void drop_slot(Audio *a, uint32_t slot, Sample **garbage) {
    for (Sample *s = a->samples, *next; s; s = next) {
        next = s->next;
        if (s->slot != slot) continue;
        s->slot = NO_SLOT;
        s->dropped = 1;
        release_if_unused(a, s, garbage);
    }
}

// A sound that is put in a slot takes the place of the one there. Voices of that go on with what they have.
static void create(Audio *a, const Command *c, const uint8_t *bytes) {
    Sample *garbage = NULL;
    uint64_t hash = hash_of(bytes, c->byte_count, ((uint64_t)c->rate << 32) + c->channels);
    ma_spinlock_lock(&a->lock);
    drop_slot(a, c->slot, &garbage);
    // From before `pulse_audio_reset`: it is decoded already.
    for (Sample *s = a->samples; s; s = s->next) {
        if (s->dropped || s->slot != NO_SLOT || s->hash != hash) continue;
        s->slot = c->slot;
        ma_spinlock_unlock(&a->lock);
        free_all(garbage);
        return;
    }
    ma_spinlock_unlock(&a->lock);
    free_all(garbage);

    Sample *s = calloc(1, sizeof *s);
    if (!s) return;
    s->audio = a;
    s->slot = c->slot;
    s->hash = hash;
    if (c->channels == 0) {
        s->file = malloc(c->byte_count);
        if (!s->file) { free(s); return; }
        memcpy(s->file, bytes, c->byte_count);
        s->file_bytes = c->byte_count;
    } else {
        s->channels = c->channels;
        s->rate = c->rate;
        s->count = c->byte_count / 4 / c->channels;
        s->frames = ma_malloc(s->count * c->channels * sizeof(int16_t) + 2, NULL);
        if (!s->frames) { free(s); return; }
        for (uint64_t i = 0; i < s->count * c->channels; i++) {
            float x;
            memcpy(&x, bytes + 4 * i, 4);
            s->frames[i] = (int16_t)lrintf(fmaxf(-1, fminf(1, x)) * 32767);
        }
        s->ready = 1;
    }
    ma_spinlock_lock(&a->lock);
    s->next = a->samples;
    a->samples = s;
    ma_spinlock_unlock(&a->lock);
    if (!s->ready) decode_apart(s);
}

// `lock` is held.
static void carry_out(Audio *a, const Command *c, Sample **garbage) {
    if (c->op == DESTROY) {
        drop_slot(a, c->slot, garbage);
    } else if (c->op == PLAY) {
        Sample *s = a->samples;
        while (s && s->slot != c->slot) s = s->next;
        if (!s || c->group >= GROUPS) return;
        for (int i = 0; i < VOICES; i++) {
            Voice *v = &a->voices[i];
            if (v->sample) continue;
            *v = (Voice){ .sample = s, .id = c->voice, .group = c->group, .speed = c->speed, .volume = c->volume, .volume_to = c->volume,
                .pan = c->pan, .pan_to = c->pan, .fade = c->fade > 0 ? 0 : 1, .fade_step = c->fade > 0 ? 1 / (c->fade * a->rate) : 0,
                .begin = c->begin, .at = -1, .end = c->end, .loop_from = c->loop_from, .loop_to = c->loop_to };
            s->users++;
            return;
        }
    } else if (c->op == STOP) {
        for (int i = 0; i < VOICES; i++) {
            Voice *v = &a->voices[i];
            // From where it is, which may be 0.
            if (v->sample && v->id == c->voice) v->fade_step = -fmaxf(v->fade, 0.001f) / (fmaxf(c->fade, SMOOTH) * a->rate);
        }
    } else if (c->op == CHANGE) {
        for (int i = 0; i < VOICES; i++) {
            Voice *v = &a->voices[i];
            if (!v->sample || v->id != c->voice) continue;
            v->volume_to = c->volume;
            v->pan_to = c->pan;
            v->speed = c->speed;
        }
    } else if (c->op == GROUP && c->group < GROUPS) {
        a->groups_to[c->group] = c->volume;
        a->group_step[c->group] = fabsf(c->volume - a->groups[c->group]) / (fmaxf(c->fade, SMOOTH) * a->rate);
    }
}

// Everything that ../src/pulse/internal/audio.blood calls.

// Without `device`, `pulse_audio_render` is all that asks for sound. Also returns an `Audio` if there is no sound device: then
// nothing is heard. NULL only if there is no memory.
void *pulse_audio_open(uint32_t device) {
    Audio *a = calloc(1, sizeof *a);
    if (!a) return NULL;
    a->rate = 48000;
    a->running = 1;
    for (int g = 0; g < GROUPS; g++) a->groups[g] = a->groups_to[g] = 1;
    if (!device) return a;
    ma_device_config config = ma_device_config_init(ma_device_type_playback);
    config.playback.format = ma_format_f32;
    config.playback.channels = 2;
    config.sampleRate = a->rate;
    config.dataCallback = on_device;
    config.pUserData = a;
    config.performanceProfile = ma_performance_profile_low_latency;
    config.noPreSilencedOutputBuffer = MA_TRUE;
    if (ma_device_init(NULL, &config, &a->device) != MA_SUCCESS) return a;
    if (ma_device_start(&a->device) != MA_SUCCESS) {
        ma_device_uninit(&a->device);
        return a;
    }
    a->has_device = 1;
    return a;
}

void pulse_audio_close(void *audio) {
    Audio *a = audio;
    if (!a) return;
    if (a->has_device) ma_device_uninit(&a->device);
    wait_for_decoders(a);
    free_all(a->samples);
    free(a);
}

void pulse_audio_run(void *audio, const Command *commands, size_t count, const uint8_t *bytes, size_t byte_count) {
    Audio *a = audio;
    if (!a) return;
    for (size_t i = 0; i < count; i++) {
        const Command *c = &commands[i];
        if (c->op == CREATE) {
            if ((uint64_t)c->first_byte + c->byte_count <= byte_count) create(a, c, bytes + c->first_byte);
            continue;
        }
        Sample *garbage = NULL;
        ma_spinlock_lock(&a->lock);
        carry_out(a, c, &garbage);
        ma_spinlock_unlock(&a->lock);
        free_all(garbage);
    }
}

// For another game, or the same one made again: silence, and empty slots. What the old one had loaded is kept until
// `pulse_audio_settle`, so that a new one with the same files need not decode them.
void pulse_audio_reset(void *audio) {
    Audio *a = audio;
    if (!a) return;
    ma_spinlock_lock(&a->lock);
    for (int i = 0; i < VOICES; i++) if (a->voices[i].sample) a->voices[i].fade_step = -1 / (SMOOTH * a->rate);
    for (Sample *s = a->samples; s; s = s->next) s->slot = NO_SLOT;
    for (int g = 0; g < GROUPS; g++) {
        a->groups_to[g] = 1;
        a->group_step[g] = 1 / (SMOOTH * a->rate);
    }
    ma_spinlock_unlock(&a->lock);
}

void pulse_audio_settle(void *audio) {
    Audio *a = audio;
    if (!a) return;
    Sample *garbage = NULL;
    ma_spinlock_lock(&a->lock);
    drop_slot(a, NO_SLOT, &garbage);
    ma_spinlock_unlock(&a->lock);
    free_all(garbage);
}

// Stops all voices where they are, or lets them go on.
void pulse_audio_pause(void *audio, uint32_t paused) {
    Audio *a = audio;
    if (!a) return;
    ma_spinlock_lock(&a->lock);
    a->paused = paused != 0;
    ma_spinlock_unlock(&a->lock);
}

// Whether there is a device that somebody may hear.
uint32_t pulse_audio_is_heard(void *audio) {
    Audio *a = audio;
    return a && a->has_device && a->device.pContext->backend != ma_backend_null;
}

// A file for somebody who wants to look at it: `info` gets its channels, its rate, and how many numbers there are, and the numbers wait
// for `pulse_audio_unpacked`. NULL if it cannot be decoded.
void *pulse_audio_unpack(const uint8_t *bytes, size_t byte_count, uint32_t *info, size_t info_count) {
    if (info_count < 3) return NULL;
    ma_decoder_config config = ma_decoder_config_init(ma_format_f32, 0, 0);
    ma_uint64 frames = 0;
    void *out = NULL;
    if (ma_decode_memory(bytes, byte_count, &config, &frames, &out) != MA_SUCCESS) return NULL;
    if (frames * config.channels > 0xffffffffu) { ma_free(out, NULL); return NULL; }
    info[0] = config.channels;
    info[1] = config.sampleRate;
    info[2] = (uint32_t)(frames * config.channels);
    return out;
}

// Copies them, and gives back their memory.
void pulse_audio_unpacked(void *unpacked, float *out, size_t count) {
    memcpy(out, unpacked, count * sizeof(float));
    ma_free(unpacked, NULL);
}

// For tests, without a device: the next `count / 2` frames, 48000 a second, left and right in turn. Waits for files to be decoded.
void pulse_audio_render(void *audio, float *out, size_t count) {
    Audio *a = audio;
    if (!a || a->has_device) return;
    wait_for_decoders(a);
    mix(a, out, (uint32_t)(count / 2));
}
