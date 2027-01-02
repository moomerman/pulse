// Pulse (https://github.com/moomerman/pulse), Copyright (c) 2026 Richard Taylor, MIT licence.
//
// Runs a pulse game in a page: passes on the page's input, updates the game once per animation frame, and
// draws it with the browser's WebGPU. A game's page needs only this:
//
//     <!doctype html>
//     <html lang="en">
//     <meta charset="utf-8">
//     <meta name="viewport" content="width=device-width, initial-scale=1">
//     <title>Bat</title>
//     <link rel="icon" href="data:,">
//     <script type="module">
//       import { play } from '../../pulse/web/host.js'
//       play('bat.wasm')
//     </script>
//
// Everything about the picture comes from the module (src/web/web.blood): shader, vertex layout, blend modes,
// textures, triangles, the list of draws, uniform contents, clear colour. This file owns the canvas, the GPU
// objects and the clock, and fetches the files that the game needs. src/pulse/internal/frame.blood describes the data, and how a frame is drawn.
// So it is with sounds: the module says what to play, and src/pulse/internal/audio.blood describes how it does.

/// `Op` in web.blood.
const LOAD = 0, OPEN = 1, UPDATE = 2, DRAW = 3, CLOSE = 4
/// `TextureCommand.op` in frame.blood.
const CREATE = 0, WRITE = 1, DESTROY = 2, SHADER = 3
/// `Draw.whole` and `PICTURES` in frame.blood.
const PICTURE = 1, BACK = 3, OVER = 4, PICTURES = 3
/// `SoundCommand.op` in audio.blood. `CREATE` is 0 there, too.
const REMOVE = 1, PLAY = 2, STOP = 3, CHANGE = 4, GROUP = 5
/// Of `Call`, `Setup`, `FrameInfo` in web.blood, `Draw` and `TextureCommand` in frame.blood, and `SoundCommand` in audio.blood.
const CALL_BYTES = 120, SETUP_BYTES = 92, INFO_FIELDS = 16, DRAW_FIELDS = 12, COMMAND_FIELDS = 7, SOUND_FIELDS = 16
/// Of `PadReading` in pad_reader.blood, and the most that are passed on.
const PAD_FIELDS = 8, PADS = 16
/// `phase` of `web_touch` in web.blood.
const TOUCH_DOWN = 0, TOUCH_MOVE = 1, TOUCH_UP = 2

/// The module and its memory. After an exception the instance must not be used again.
class GameModule {
  /// Fetches the module, and then the files that the game says it needs, from the folder `assets`. `start` is the game's
  /// time in its first update, in seconds. `seed` is a BigInt.
  static async load(url, assets, start, seed) {
    const response = await fetch(url)
    if (!response.ok) throw new Error(`${url}: HTTP ${response.status}. Has it been built?`)
    // Not instantiateStreaming, which insists on the server sending application/wasm.
    const { instance } = await WebAssembly.instantiate(await response.arrayBuffer(), {})
      .catch((error) => { throw new Error(`${url}: ${error.message}`) })
    const game = new GameModule(url, instance.exports)
    // Two games on one site have different modules.
    game.storageKey = `pulse ${new URL(url, location.href).pathname}`
    await game.loadAssets(assets)
    game.open(start, seed)
    return game
  }

  constructor(url, exports) {
    this.url = url
    this.exports = exports
    exports.__wasm_call_ctors?.()
    this.callPtr = this.alloc(CALL_BYTES)
    this.keyCode = this.alloc(32)
    this.pads = this.alloc(PADS * PAD_FIELDS * 4)
    this.uniform = null
    // Room for the arrays of a picture. Each grows to the largest so far.
    this.vertices = { ptr: 0, bytes: 0 }
    this.triangles = { ptr: 0, bytes: 0 }
    this.draws = { ptr: 0, bytes: 0 }
    this.settings = { ptr: 0, bytes: 0 }
    // `Call` in web.blood. `call` writes the fields before `page`, and `time`; `web_game` writes `page`.
    this.bytes(this.callPtr, CALL_BYTES).fill(0)
  }

  /// `Call.page`: what it is a handle for depends on the last `Op`.
  page() {
    return this.callView().getBigUint64(24, true)
  }

  /// Gives the module every file that it asks for. All are fetched at once, and then those that they name.
  async loadAssets(folder) {
    this.call(LOAD, 0)
    const loading = this.page()
    this.remember(loading)
    const nameOf = (i) => this.text((ptr, bytes) => this.exports.web_asset_name(loading, i, ptr, bytes))
    for (let first = 0; ;) {
      const names = []
      for (let name; (name = nameOf(first + names.length)) !== '';) names.push(name)
      if (names.length === 0) return
      const files = await Promise.all(names.map(async (name) => {
        const url = `${folder}/${name.split('/').map(encodeURIComponent).join('/')}`
        const response = await fetch(url).catch((error) => { throw new Error(`${url}: ${error.message}`) })
        if (!response.ok) throw new Error(`${url}: HTTP ${response.status}. The game needs this file.`)
        return new Uint8Array(await response.arrayBuffer())
      }))
      files.forEach((file, i) => {
        const room = Math.max(file.length, 1)
        const ptr = this.alloc(room)
        this.bytes(ptr, file.length).set(file)
        this.check(this.exports.web_asset(loading, first + i, ptr, file.length), 'web_asset')
        this.exports.blood_free(ptr, room)
      })
      first += names.length
    }
  }

  /// Gives the game what `keep` has kept.
  remember(loading) {
    let text = ''
    try {
      text = localStorage.getItem(this.storageKey) ?? ''
    } catch {}
    const bytes = new TextEncoder().encode(text)
    const room = Math.max(bytes.length, 1)
    const ptr = this.alloc(room)
    this.bytes(ptr, bytes.length).set(bytes)
    this.check(this.exports.web_remember(loading, ptr, bytes.length), 'web_remember')
    this.exports.blood_free(ptr, room)
  }

  /// Without cookies, or in a private window, there may be nowhere to keep it.
  keep() {
    const text = this.text((ptr, bytes) => this.exports.web_kept(this.handle, ptr, bytes))
    try {
      localStorage.setItem(this.storageKey, text)
    } catch {}
  }

  open(start, seed) {
    const view = this.callView()
    view.setBigUint64(32, seed, true)
    view.setUint32(48, document.hasFocus() ? 1 : 0, true)
    view.setFloat64(40, start, true)
    view.setUint32(0, OPEN, true)
    if (!this.exports.web_game(this.callPtr)) {
      const refusal = this.page()
      const reason = this.text((ptr, bytes) => this.exports.web_message(refusal, ptr, bytes))
      throw new Error(reason || `${this.url}: web_game failed`)
    }
    this.handle = this.page()
  }

  /// The text that `copy(ptr, bytes)` puts there. It returns the length of the text, which may be more than `bytes`; then
  /// it has copied nothing, and is called again.
  text(copy) {
    for (let room = 256; ;) {
      const ptr = this.alloc(room)
      const length = copy(ptr, room)
      const text = length <= room ? new TextDecoder().decode(this.bytes(ptr, length)) : null
      this.exports.blood_free(ptr, room)
      if (text !== null) return text
      room = length
    }
  }

  alloc(bytes) {
    const ptr = this.exports.blood_alloc(bytes, 16) >>> 0
    this.check(ptr !== 0, 'blood_alloc')
    return ptr
  }

  check(ok, name) {
    if (!ok) throw new Error(`${this.url}: ${name} failed`)
  }

  /// Good only until the next call into the module, like `bytes`.
  callView() {
    return new DataView(this.exports.memory.buffer, this.callPtr, CALL_BYTES)
  }

  /// Calls the one export that the game itself has, for what depends on the game's type. `time` is in seconds.
  /// `area` is the canvas: `width` by `height` points (CSS pixels), and `pixelWidth` by `pixelHeight` pixels.
  call(op, time, area = { width: 0, height: 0, pixelWidth: 0, pixelHeight: 0 }) {
    const view = this.callView()
    view.setUint32(0, op, true)
    view.setFloat32(4, area.width, true)
    view.setFloat32(8, area.height, true)
    view.setUint32(12, area.pixelWidth, true)
    view.setUint32(16, area.pixelHeight, true)
    view.setFloat64(40, time, true)
    this.check(this.exports.web_game(this.callPtr), 'web_game')
  }

  /// A view of module memory. Good only until the next call into the module, which may grow memory.
  bytes(ptr, length) {
    return new Uint8Array(this.exports.memory.buffer, ptr, length)
  }

  /// `Setup` in web.blood, with the shader's text in place of its length.
  setup() {
    const ptr = this.alloc(SETUP_BYTES)
    this.exports.web_setup(ptr)
    const [shaderBytes, vertexStride, positionOffset, uvOffset, colorOffset, uniformBytes, samples,
      shadedStride, shadedFrameOffset, shadedMoreOffset, settingsBytes, ...factors] =
      new Uint32Array(this.exports.memory.buffer, ptr, SETUP_BYTES / 4)
    this.exports.blood_free(ptr, SETUP_BYTES)
    const blends = []
    for (let i = 0; i < factors.length; i += 4) blends.push(factors.slice(i, i + 4))

    const text = this.alloc(shaderBytes)
    this.check(this.exports.web_shader(text, shaderBytes), 'web_shader')
    const shader = new TextDecoder().decode(this.bytes(text, shaderBytes))
    this.exports.blood_free(text, shaderBytes)

    this.uniform = { ptr: this.alloc(uniformBytes), bytes: uniformBytes }
    return {
      shader, vertexStride, positionOffset, uvOffset, colorOffset, uniformBytes, samples,
      shadedStride, shadedFrameOffset, shadedMoreOffset, settingsBytes, blends,
    }
  }

  /// Makes `buffer` at least `bytes` long; its contents are lost if it has to grow.
  reserve(buffer, bytes) {
    if (buffer.bytes >= bytes) return
    if (buffer.ptr !== 0) this.exports.blood_free(buffer.ptr, buffer.bytes)
    buffer.bytes = 0
    buffer.ptr = this.alloc(bytes * 2)
    buffer.bytes = bytes * 2
  }

  /// False for a key that the module does not know. `code` is a `KeyboardEvent.code`.
  key(code, down) {
    const { read, written } = new TextEncoder().encodeInto(code, this.bytes(this.keyCode, 32))
    return read === code.length && this.exports.web_key(this.handle, this.keyCode, written, down) !== 0
  }

  /// Tells the module how the gamepads are. The browser has no events for that. It shows one only after a button of it was pressed.
  readPads(focused) {
    // Absent without https, and refused in a frame that may not use it.
    let found = []
    try {
      found = navigator.getGamepads?.() ?? []
    } catch {}
    // In another layout nobody knows which button is which.
    const pads = [...found].filter((pad) => pad?.connected && pad.mapping === 'standard').slice(0, PADS)
    const view = new DataView(this.exports.memory.buffer, this.pads, PADS * PAD_FIELDS * 4)
    pads.forEach(({ index, buttons, axes }, i) => {
      const at = i * PAD_FIELDS * 4
      // The first sixteen are numbered as the module does. 6 and 7 are the triggers.
      let down = 0
      for (let b = 0; b < 16; b++) if (buttons[b]?.pressed && b !== 6 && b !== 7) down |= 1 << b
      view.setUint32(at, index, true)
      view.setUint32(at + 4, down, true)
      const numbers = [axes[0], axes[1], axes[2], axes[3], buttons[6]?.value, buttons[7]?.value]
      numbers.forEach((x, k) => view.setFloat32(at + 8 + 4 * k, x ?? 0, true))
    })
    this.exports.web_pads(this.handle, this.pads, pads.length, focused ? 1 : 0)
  }

  /// Moves the game on to `now`, in seconds from any start.
  update(now, area) {
    this.call(UPDATE, now, area)
  }

  close() {
    this.call(CLOSE, 0)
  }

  /// Draws the game as it is, which does not change it. The arrays are views: see `bytes`. If there is work to do
  /// on the textures first, `runCommands(commands, bytes)` is called with it, once. So is `playSounds(view, bytes)`, with a `DataView` of
  /// the commands, if there is something to do for the ears.
  draw(area, runCommands, playSounds) {
    this.call(DRAW, 0, area)
    // `Call.picture`, a `FrameInfo` in web.blood.
    const info = this.callPtr + 52
    const [vertexFloats, triangleCount, drawCount, commandCount, textureBytes, soundCount, soundBytes, , , , , quit, settingFloats, keptBytes, fullScreen, pointerHidden] =
      new Uint32Array(this.exports.memory.buffer, info, INFO_FIELDS)
    const [r, g, b, a] = new Float32Array(this.exports.memory.buffer, info + 28, 4)
    if (commandCount > 0) this.textures(commandCount, textureBytes, runCommands)
    if (soundCount > 0) this.sounds(soundCount, soundBytes, playSounds)
    if (keptBytes > 0) this.keep()

    this.reserve(this.vertices, vertexFloats * 4)
    this.reserve(this.triangles, triangleCount * 12)
    this.reserve(this.draws, drawCount * DRAW_FIELDS * 4)
    this.reserve(this.settings, settingFloats * 4)
    this.check(this.exports.web_copy(this.handle, this.vertices.ptr, vertexFloats / 8, this.triangles.ptr, triangleCount,
      this.draws.ptr, drawCount, this.settings.ptr, settingFloats, this.uniform.ptr, this.uniform.bytes / 4), 'web_copy')
    return {
      quit: quit !== 0,
      fullScreen,
      pointerHidden: pointerHidden !== 0,
      clear: { r, g, b, a },
      vertices: this.bytes(this.vertices.ptr, vertexFloats * 4),
      indices: this.bytes(this.triangles.ptr, triangleCount * 12),
      draws: new Uint32Array(this.exports.memory.buffer, this.draws.ptr, drawCount * DRAW_FIELDS),
      settings: this.bytes(this.settings.ptr, settingFloats * 4),
      uniform: this.bytes(this.uniform.ptr, this.uniform.bytes),
    }
  }

  textures(commandCount, byteCount, runCommands) {
    const commandBytes = commandCount * COMMAND_FIELDS * 4
    const commands = this.alloc(commandBytes)
    const pixels = this.alloc(Math.max(byteCount, 1))
    this.check(this.exports.web_textures(this.handle, commands, commandCount, pixels, byteCount), 'web_textures')
    runCommands(new Uint32Array(this.exports.memory.buffer, commands, commandCount * COMMAND_FIELDS), this.bytes(pixels, byteCount))
    this.exports.blood_free(pixels, Math.max(byteCount, 1))
    this.exports.blood_free(commands, commandBytes)
  }

  sounds(commandCount, byteCount, playSounds) {
    const commandBytes = commandCount * SOUND_FIELDS * 4
    const commands = this.alloc(commandBytes)
    const bytes = this.alloc(Math.max(byteCount, 1))
    this.check(this.exports.web_sounds(this.handle, commands, commandCount, bytes, byteCount), 'web_sounds')
    playSounds(new DataView(this.exports.memory.buffer, commands, commandBytes), this.bytes(bytes, byteCount))
    this.exports.blood_free(bytes, Math.max(byteCount, 1))
    this.exports.blood_free(commands, commandBytes)
  }
}

/// By the numbers in `Blend` in frame.blood.
const BLEND_FACTORS = ['zero', 'one', 'dst', 'one-minus-src-alpha']
/// In the order of `sampler_index` in frame.blood.
const FILTER_MODES = ['nearest', 'linear']
const ADDRESS_MODES = ['clamp-to-edge', 'repeat', 'mirror-repeat']

/// The browser's counterpart of src/pulse/internal/renderer.blood, step for step. Change both together.
class Renderer {
  /// `onRefused(message)` is called if the browser finds a mistake in a shader of the game's.
  constructor(device, context, format, setup, onRefused) {
    this.device = device
    this.setup = setup
    this.onRefused = onRefused
    this.context = context
    this.format = format
    this.samples = setup.samples
    this.msaa = null
    this.vertices = null
    this.indices = null
    // By slot.
    this.textures = []
    // As large as the canvas: what draws of whole pictures read, at most PICTURES.
    this.pictures = []
    // By slot, too: a pipeline for each blend mode.
    this.shaders = []
    // Opaque, like the native window. The preferred format is never an `-srgb` one, so the module's
    // sRGB colours are stored unchanged.
    context.configure({ device, format, alphaMode: 'opaque' })

    const module = device.createShaderModule({ label: 'pulse', code: setup.shader })
    const frameLayout = device.createBindGroupLayout({
      entries: [
        { binding: 0, visibility: GPUShaderStage.VERTEX, buffer: { type: 'uniform', minBindingSize: setup.uniformBytes } },
        { binding: 1, visibility: GPUShaderStage.FRAGMENT, sampler: { type: 'filtering' } },
      ],
    })
    this.textureLayout = device.createBindGroupLayout({
      entries: [{ binding: 0, visibility: GPUShaderStage.FRAGMENT, texture: { sampleType: 'float' } }],
    })
    // Of shaders alone: shade.blood.
    this.frameLayout = frameLayout
    this.settingsLayout = device.createBindGroupLayout({
      entries: [{
        binding: 0,
        visibility: GPUShaderStage.FRAGMENT,
        buffer: { type: 'uniform', hasDynamicOffset: true, minBindingSize: setup.settingsBytes },
      }],
    })
    this.settings = null
    this.settingsGroup = null
    this.uniform = device.createBuffer({
      label: 'pulse screen',
      size: setup.uniformBytes,
      usage: GPUBufferUsage.UNIFORM | GPUBufferUsage.COPY_DST,
    })
    // By the `blend` of a draw: see FRAGMENT_MAINS in frame.blood.
    this.pipelines = ['fs_main', 'fs_text'].flatMap((entryPoint) => this.blendPipelines('pulse', module, entryPoint, setup.vertexStride, [
      { shaderLocation: 0, offset: setup.positionOffset, format: 'float32x2' },
      { shaderLocation: 1, offset: setup.uvOffset, format: 'float32x2' },
      { shaderLocation: 2, offset: setup.colorOffset, format: 'float32x4' },
    ], [frameLayout, this.textureLayout]))
    this.frameGroups = ADDRESS_MODES.flatMap((wrap) => FILTER_MODES.map((filter) => device.createBindGroup({
      layout: frameLayout,
      entries: [
        { binding: 0, resource: { buffer: this.uniform } },
        {
          binding: 1,
          resource: device.createSampler({ addressModeU: wrap, addressModeV: wrap, addressModeW: wrap, magFilter: filter, minFilter: filter }),
        },
      ],
    })))
  }

  /// One for each of the module's blend modes.
  blendPipelines(label, module, entryPoint, arrayStride, attributes, bindGroupLayouts) {
    const layout = this.device.createPipelineLayout({ bindGroupLayouts })
    return this.setup.blends.map(([srcColor, dstColor, srcAlpha, dstAlpha]) => this.device.createRenderPipeline({
      label,
      layout,
      vertex: { module, entryPoint: 'vs_main', buffers: [{ arrayStride, attributes }] },
      fragment: {
        module,
        entryPoint,
        targets: [{
          format: this.format,
          blend: {
            color: { operation: 'add', srcFactor: BLEND_FACTORS[srcColor], dstFactor: BLEND_FACTORS[dstColor] },
            alpha: { operation: 'add', srcFactor: BLEND_FACTORS[srcAlpha], dstFactor: BLEND_FACTORS[dstAlpha] },
          },
        }],
      },
      primitive: { topology: 'triangle-list' },
      multisample: { count: this.samples },
    }))
  }

  /// The pipelines of a game's shader. The browser says later whether it takes it.
  shaderPipelines(code) {
    const name = code.slice(code.lastIndexOf('\n// ') + 4)
    const setup = this.setup
    this.device.pushErrorScope('validation')
    const module = this.device.createShaderModule({ label: name, code })
    const pipelines = this.blendPipelines(name, module, 'pulse_shade', setup.shadedStride, [
      { shaderLocation: 0, offset: setup.positionOffset, format: 'float32x2' },
      { shaderLocation: 1, offset: setup.uvOffset, format: 'float32x2' },
      { shaderLocation: 2, offset: setup.colorOffset, format: 'float32x4' },
      { shaderLocation: 3, offset: setup.shadedFrameOffset, format: 'float32x4' },
      { shaderLocation: 4, offset: setup.shadedMoreOffset, format: 'float32x4' },
    ], [this.frameLayout, this.textureLayout, this.settingsLayout])
    Promise.all([this.device.popErrorScope(), module.getCompilationInfo()]).then(([error, info]) => {
      if (!error) return
      const mistake = info.messages.find((m) => m.type === 'error')
      this.onRefused(mistake ? `${name}, line ${mistake.lineNum}: ${mistake.message}` : `${name}: ${error.message}`)
    }, () => {})
    return pipelines
  }

  /// Carries out `TextureCommand`s. Call it between two frames.
  runCommands(commands, bytes) {
    for (let i = 0; i < commands.length; i += COMMAND_FIELDS) {
      const [op, slot, x, y, width, height, firstByte] = commands.subarray(i, i + COMMAND_FIELDS)
      if (op === CREATE) {
        const texture = this.device.createTexture({
          label: 'pulse texture',
          size: [width, height],
          format: 'rgba8unorm',
          usage: GPUTextureUsage.TEXTURE_BINDING | GPUTextureUsage.COPY_DST,
        })
        const group = this.device.createBindGroup({ layout: this.textureLayout, entries: [{ binding: 0, resource: texture.createView() }] })
        this.textures[slot] = { texture, group }
      } else if (op === WRITE) {
        this.device.queue.writeTexture({ texture: this.textures[slot].texture, origin: [x, y] }, bytes,
          { offset: firstByte, bytesPerRow: width * 4, rowsPerImage: height }, [width, height])
      } else if (op === DESTROY) {
        this.textures[slot]?.texture.destroy()
        this.textures[slot] = null
        this.shaders[slot] = null
      } else if (op === SHADER) {
        this.shaders[slot] = this.shaderPipelines(new TextDecoder().decode(bytes.subarray(firstByte, firstByte + width)))
      }
    }
  }

  /// `buffer` if it holds `bytes`, otherwise a new one with room to spare.
  fit(buffer, bytes, usage, label) {
    if (buffer && buffer.size >= bytes) return buffer
    buffer?.destroy()
    return this.device.createBuffer({ label, size: Math.max(bytes * 2, 16384), usage: usage | GPUBufferUsage.COPY_DST })
  }

  picture(k, { width, height }) {
    if (!this.pictures[k]) {
      const texture = this.device.createTexture({
        label: 'pulse picture',
        size: [width, height],
        format: this.format,
        usage: GPUTextureUsage.TEXTURE_BINDING | GPUTextureUsage.RENDER_ATTACHMENT,
      })
      this.pictures[k] = { texture, group: this.device.createBindGroup({ layout: this.textureLayout, entries: [{ binding: 0, resource: texture.createView() }] }) }
    }
    return this.pictures[k].texture
  }

  /// Clears the canvas and draws the frame. Its textures must be there: see `runCommands`.
  render(frame) {
    const target = this.context.getCurrentTexture()
    if (this.msaa?.width !== target.width || this.msaa?.height !== target.height) {
      this.msaa?.destroy()
      for (const { texture } of this.pictures) texture.destroy()
      this.pictures = []
      this.msaa = this.device.createTexture({
        label: 'pulse msaa',
        size: [target.width, target.height],
        format: this.format,
        sampleCount: this.samples,
        usage: GPUTextureUsage.RENDER_ATTACHMENT,
      })
    }
    const queue = this.device.queue
    this.vertices = this.fit(this.vertices, frame.vertices.byteLength, GPUBufferUsage.VERTEX, 'pulse vertices')
    this.indices = this.fit(this.indices, frame.indices.byteLength, GPUBufferUsage.INDEX, 'pulse indices')
    if (frame.settings.byteLength > 0) {
      const before = this.settings
      this.settings = this.fit(before, frame.settings.byteLength, GPUBufferUsage.UNIFORM, 'pulse settings')
      if (this.settings !== before) {
        const buffer = { buffer: this.settings, size: this.setup.settingsBytes }
        this.settingsGroup = this.device.createBindGroup({ layout: this.settingsLayout, entries: [{ binding: 0, resource: buffer }] })
      }
      queue.writeBuffer(this.settings, 0, frame.settings)
    }
    queue.writeBuffer(this.uniform, 0, frame.uniform)
    queue.writeBuffer(this.vertices, 0, frame.vertices)
    queue.writeBuffer(this.indices, 0, frame.indices)

    const encoder = this.device.createCommandEncoder()
    // A pass ends in the canvas, or in a texture for a draw of the whole picture.
    const endsPass = (whole) => whole !== 0 && whole !== OVER
    const lastWhole = frame.draws.findLastIndex((field, i) => i % DRAW_FIELDS === DRAW_FIELDS - 1 && endsPass(field))
    let passes = 0
    const begin = (from, clearValue) => {
      const pass = encoder.beginRenderPass({
        colorAttachments: [{
          view: this.msaa.createView(),
          resolveTarget: (from < lastWhole ? this.picture(passes % PICTURES, target) : target).createView(),
          clearValue,
          loadOp: 'clear',
          storeOp: 'discard',
        }],
      })
      pass.setVertexBuffer(0, this.vertices)
      pass.setIndexBuffer(this.indices, 'uint32')
      return pass
    }
    let pass = begin(0, frame.clear)
    for (let i = 0; i < frame.draws.length; i += DRAW_FIELDS) {
      const [firstIndex, indexCount, texture, sampler, blend, x, y, width, height, shader, settings, whole] = frame.draws.subarray(i, i + DRAW_FIELDS)
      if (endsPass(whole)) {
        pass.end()
        passes += 1
        pass = begin(i + DRAW_FIELDS, [0, 0, 0, 0])
      }
      const before = { [PICTURE]: 1, [OVER]: 1, [BACK]: 2 }[whole]
      const { group } = before ? this.pictures[(passes - before) % PICTURES] : this.textures[texture]
      // Slot 0 holds the white pixel, so there is never a shader.
      pass.setPipeline(shader === 0 ? this.pipelines[blend] : this.shaders[shader][blend])
      if (shader !== 0) pass.setBindGroup(2, this.settingsGroup, [settings * this.setup.settingsBytes])
      pass.setBindGroup(0, this.frameGroups[sampler])
      pass.setBindGroup(1, group)
      pass.setScissorRect(x, y, width, height)
      pass.drawIndexed(indexCount, 1, firstIndex)
    }
    pass.end()
    queue.submit([encoder.finish()])
  }
}

/// Seconds in which a loudness changes, so that it does not click.
const SMOOTH = 0.008
/// Of `SoundGroup` in sound.blood.
const GROUPS = 3
/// How far the curve below reaches.
const LOUDEST = 4

/// An `AudioParam` that is moved evenly, and can be moved again on its way. What `value` says then is not the same in every browser.
class Dial {
  constructor(param, value) {
    this.param = param
    this.from = this.to = param.value = value
    this.begin = this.end = 0
  }

  glide(to, seconds, now) {
    const at = now >= this.end ? this.to : this.from + (this.to - this.from) * (now - this.begin) / (this.end - this.begin)
    this.param.cancelScheduledValues(0)
    this.param.setValueAtTime(at, now)
    this.param.linearRampToValueAtTime(to, now + seconds)
    Object.assign(this, { from: at, to, begin: now, end: now + seconds })
  }
}

/// The browser's counterpart of native/audio.c. Change both together.
///
/// A page may not make a sound before the player has pressed a key or a button in it. What goes round is kept until then, and the rest is not heard.
class Speaker {
  constructor() {
    // Made for the first sound, since many games have none.
    this.context = null
    // By slot: `{ buffer }`, null until it is decoded, or `{ failed: true }`.
    this.samples = []
    // By number.
    this.voices = new Map()
    this.groups = []
    this.touched = false
    this.hidden = document.hidden
  }

  open() {
    const context = new AudioContext({ latencyHint: 'interactive' })
    // Above 0.8 it bends, and never goes past 1. audio.c has the same curve.
    const soften = (x) => Math.abs(x) <= 0.8 ? x : Math.sign(x) * (0.8 + 0.2 * Math.tanh((Math.abs(x) - 0.8) / 0.2))
    const shaper = new WaveShaperNode(context, { curve: Float32Array.from({ length: 8001 }, (_, i) => soften((i / 4000 - 1) * LOUDEST)) })
    const all = new GainNode(context, { gain: 1 / LOUDEST })
    this.running = new GainNode(context)
    all.connect(shaper).connect(this.running).connect(context.destination)
    for (let i = 0; i < GROUPS; i++) {
      const node = new GainNode(context)
      node.connect(all)
      this.groups.push({ node, dial: new Dial(node.gain, 1) })
    }
    this.context = context
    this.hush()
  }

  /// After every key and button: from the first on, sounds are allowed.
  touch() {
    this.touched = true
    if (!this.hidden && this.context?.state === 'suspended') this.context.resume().catch(() => {})
  }

  isAllowed() {
    return this.context.state === 'running' || (navigator.userActivation?.hasBeenActive ?? this.touched)
  }

  /// When the page is hidden everything stops where it is, like the game.
  hide(hidden) {
    this.hidden = hidden
    if (this.context) this.hush()
  }

  hush() {
    const { context, hidden } = this
    this.running.gain.setTargetAtTime(hidden ? 0 : 1, context.currentTime, SMOOTH / 3)
    if (!hidden) context.resume().catch(() => {})
    else setTimeout(() => { if (this.hidden && context.state === 'running') context.suspend() }, 1000 * SMOOTH * 4)
  }

  close() {
    this.context?.close()
    this.context = null
  }

  /// Carries out `SoundCommand`s.
  runCommands(view, bytes) {
    if (!this.context) this.open()
    for (let at = 0; at < view.byteLength; at += SOUND_FIELDS * 4) {
      const [op, slot, voice, group, firstByte, byteCount, channels, rate] = Array.from({ length: 8 }, (_, i) => view.getUint32(at + 4 * i, true))
      const [volume, pan, speed, begin, end, loopFrom, loopTo, fade] = Array.from({ length: 8 }, (_, i) => view.getFloat32(at + 32 + 4 * i, true))
      if (op === CREATE) this.create(slot, bytes.slice(firstByte, firstByte + byteCount), channels, rate)
      else if (op === REMOVE) this.samples[slot] = undefined
      else if (op === PLAY) this.play(slot, voice, group, { volume, pan, speed, begin, end, loopFrom, loopTo, fade })
      else if (op === STOP) this.stop(voice, Math.max(fade, SMOOTH))
      else if (op === CHANGE) this.change(voice, volume, pan, speed)
      else if (op === GROUP) this.groups[group].dial.glide(volume, Math.max(fade, SMOOTH), this.context.currentTime)
    }
  }

  /// Voices of what was in `slot` go on with that.
  create(slot, bytes, channels, rate) {
    const sample = { buffer: null, waiting: [] }
    this.samples[slot] = sample
    if (channels > 0) {
      sample.buffer = this.bufferOf(new Float32Array(bytes.buffer), channels, rate)
      return
    }
    this.context.decodeAudioData(bytes.buffer).then((buffer) => {
      sample.buffer = buffer
      if (this.context) for (const start of sample.waiting) start()
    }, (error) => console.warn(`a sound cannot be decoded: ${error.message}`)).finally(() => { sample.waiting = [] })
  }

  bufferOf(samples, channels, rate) {
    const frames = Math.floor(samples.length / channels)
    // Every browser takes these rates. The others are brought up to one.
    const times = rate < 8000 ? Math.ceil(8000 / rate) : 1
    const buffer = new AudioBuffer({ length: Math.max(frames * times, 1), numberOfChannels: channels, sampleRate: rate * times })
    for (let c = 0; c < channels; c++) {
      const out = buffer.getChannelData(c)
      for (let i = 0; i < frames * times; i++) {
        const k = Math.floor(i / times), a = samples[k * channels + c], b = samples[Math.min(k + 1, frames - 1) * channels + c]
        out[i] = a + (b - a) * (i % times) / times
      }
    }
    return buffer
  }

  play(slot, id, group, { volume, pan, speed, begin, end, loopFrom, loopTo, fade }) {
    const { context } = this
    const sample = this.samples[slot]
    const loop = loopTo > loopFrom
    if (!sample || (!loop && !this.isAllowed())) return
    const source = new AudioBufferSourceNode(context, { playbackRate: speed, loop, loopStart: loopFrom, loopEnd: loopTo })
    // One channel becomes two that are alike.
    const swell = new GainNode(context, { channelCount: 2, channelCountMode: 'explicit' })
    const split = new ChannelSplitterNode(context, { numberOfOutputs: 2 })
    const merge = new ChannelMergerNode(context, { numberOfInputs: 2 })
    const sides = [new GainNode(context), new GainNode(context)]
    source.connect(swell).connect(split)
    sides.forEach((side, i) => split.connect(side, i).connect(merge, 0, i))
    merge.connect(this.groups[group].node)
    const voice = {
      source, swell: new Dial(swell.gain, fade > 0 ? 0 : 1), begun: false, stopped: false,
      sides: sides.map((side, i) => new Dial(side.gain, volume * balance(pan, i))),
    }
    this.voices.set(id, voice)
    source.onended = () => {
      merge.disconnect()
      this.voices.delete(id)
    }
    const start = () => {
      if (voice.stopped) return
      voice.begun = true
      source.buffer = sample.buffer
      if (fade > 0) voice.swell.glide(1, fade, context.currentTime)
      if (loop) source.start(0, begin)
      else source.start(0, begin, end > 0 ? Math.max(end - begin, 0) : undefined)
    }
    if (sample.buffer) start()
    else sample.waiting.push(start)
  }

  stop(id, fade) {
    const voice = this.voices.get(id)
    if (!voice) return
    voice.stopped = true
    if (!voice.begun) {
      this.voices.delete(id)
      return
    }
    const now = this.context.currentTime
    voice.swell.glide(0, fade, now)
    voice.source.stop(now + fade)
  }

  change(id, volume, pan, speed) {
    const voice = this.voices.get(id)
    if (!voice) return
    const now = this.context.currentTime
    voice.sides.forEach((dial, i) => dial.glide(volume * balance(pan, i), SMOOTH, now))
    voice.source.playbackRate.setValueAtTime(speed, now)
  }
}

/// How much of the left side, 0, or of the right one, 1, is heard.
function balance(pan, side) {
  return Math.min(1, side === 0 ? 1 - pan : 1 + pan)
}

/// `points` in screen pixels. `exact` is the browser's own rounding: absent in Safari, and wrong in the
/// device emulation of Chrome's DevTools, where it ignores the emulated pixel ratio.
function pixels(points, exact) {
  const scaled = points * devicePixelRatio
  return exact !== undefined && Math.abs(exact - scaled) <= 1 ? exact : Math.round(scaled)
}

/// Keeps the canvas's pixels equal to the screen's. Returns the canvas's size in points, live.
function trackSize(canvas, maxSide, onResize) {
  const size = { width: 0, height: 0 }
  const observer = new ResizeObserver(([entry]) => {
    size.width = entry.contentRect.width
    size.height = entry.contentRect.height
    const exact = entry.devicePixelContentBoxSize?.[0]
    const width = pixels(size.width, exact?.inlineSize)
    const height = pixels(size.height, exact?.blockSize)
    canvas.width = Math.min(Math.max(width, 1), maxSide)
    canvas.height = Math.min(Math.max(height, 1), maxSide)
    onResize()
  })
  try {
    observer.observe(canvas, { box: 'device-pixel-content-box' })
  } catch {
    observer.observe(canvas)
  }
  return size
}

/// Passes the page's keyboard, mouse, wheel and touches to the game until `signal` aborts, and calls `onInput` after
/// each. The game sees them in its next update.
function forwardInput(canvas, game, signal, onInput) {
  const { exports, handle } = game
  // The `code`s of the keys that are down.
  const down = new Set()
  const listen = (target, type, handler, options) =>
    target.addEventListener(type, (event) => { handler(event); onInput() }, { signal, ...options })

  listen(window, 'keydown', (event) => {
    const shortcut = event.ctrlKey || event.metaKey || event.altKey
    // These would scroll the page.
    if (!shortcut && /^(Space|Arrow.*)$/.test(event.code)) event.preventDefault()
    if (!event.repeat) {
      down.add(event.code)
      game.key(event.code, 1)
    }
    // A `key` of one character is text; others are names such as "Enter".
    const [char, ...rest] = event.key
    if (rest.length === 0 && !event.ctrlKey && !event.metaKey) exports.web_char(handle, char.codePointAt(0))
  })
  listen(window, 'keyup', (event) => {
    // macOS does not report keys released while Command is down.
    const released = event.key === 'Meta' ? [...down, event.code] : [event.code]
    for (const code of released) {
      down.delete(code)
      game.key(code, 0)
    }
  })
  // The game lets go of everything itself when it loses the focus.
  const focus = (focused) => {
    if (!focused) down.clear()
    exports.web_focus(handle, focused ? 1 : 0)
  }
  listen(window, 'blur', () => focus(false))
  listen(window, 'focus', () => focus(true))
  // Another tab: not every browser also sends `blur`.
  listen(document, 'visibilitychange', () => focus(!document.hidden && document.hasFocus()))

  listen(document, 'fullscreenchange', () => exports.web_full_screen(handle, document.fullscreenElement === canvas ? 1 : 0))

  const move = (event) => {
    const { left, top } = canvas.getBoundingClientRect()
    exports.web_mouse_move(handle, event.clientX - left, event.clientY - top)
  }
  // On the window, so that a drag can leave the canvas.
  listen(window, 'mousemove', move)
  listen(canvas, 'mousedown', (event) => {
    move(event)
    exports.web_mouse_button(handle, event.button, 1)
  })
  listen(window, 'mouseup', (event) => {
    move(event)
    exports.web_mouse_button(handle, event.button, 0)
  })

  // `preventDefault` keeps the page from scrolling and zooming, and the browser from sending the first finger again as a mouse: the module
  // does that itself.
  const touch = (phase) => (event) => {
    event.preventDefault()
    // In a frame of another page, which the browser would have done.
    if (phase === TOUCH_DOWN && !document.hasFocus()) window.focus()
    const { left, top } = canvas.getBoundingClientRect()
    for (const { identifier, clientX, clientY } of event.changedTouches) {
      exports.web_touch(handle, identifier >>> 0, phase, clientX - left, clientY - top)
    }
  }
  // A finger belongs to the canvas until it is lifted, wherever it goes.
  for (const [type, phase] of [['touchstart', TOUCH_DOWN], ['touchmove', TOUCH_MOVE], ['touchend', TOUCH_UP], ['touchcancel', TOUCH_UP]]) {
    listen(canvas, type, touch(phase), { passive: false })
  }
  if (matchMedia('(pointer: coarse)').matches) exports.web_touch_screen(handle)

  listen(canvas, 'contextmenu', (event) => event.preventDefault())
  // How far one step of a wheel scrolls, in pixels, lines and pages. Browsers differ; this is close.
  const step = [100, 3, 1]
  listen(canvas, 'wheel', (event) => {
    event.preventDefault()
    exports.web_scroll(handle, -event.deltaX / step[event.deltaMode], -event.deltaY / step[event.deltaMode])
  }, { passive: false })
}

/// Fills the whole screen with the game, or stops that. The browser may refuse, and then the game hears that nothing has changed.
async function fillScreen(canvas, on) {
  try {
    if (on) await canvas.requestFullscreen()
    else if (document.fullscreenElement) await document.exitFullscreen()
  } catch {}
  document.dispatchEvent(new Event('fullscreenchange'))
}

/// Seconds from `?t=`, or null to run the clock.
function frozenTime(query) {
  const text = query.get('t')
  if (text === null) return null
  const t = Number(text)
  if (text.trim() === '' || !(t >= 0 && t < 1e9)) throw new Error(`?t= needs a number of seconds, not "${text}"`)
  return t
}

/// What the game gets its random numbers from: `?seed=`, or another number every time. A BigInt of 64 bits.
function chooseSeed(query) {
  const text = query.get('seed')
  if (text === null) return crypto.getRandomValues(new BigUint64Array(1))[0]
  if (!/^\d{1,20}$/.test(text) || BigInt(text) >= 2n ** 64n) throw new Error(`?seed= needs a whole number below 2^64, not "${text}"`)
  return BigInt(text)
}

/// Runs the game in `wasmUrl`, which is relative to the page, and says so on the page when it quits or cannot
/// go on. Every option may be left out:
/// - `assets`: the folder with the files that the game asks for, relative to the page. Otherwise `assets`.
/// - `canvas`: an element of the page. Otherwise the game fills the page with one of its own.
/// - `title`: the game's name, for the tab, messages and screen readers. Otherwise the page's `<title>`.
/// - `onQuit()`, `onError(message)`: called at most once, instead of showing a message.
export function play(wasmUrl, { assets = 'assets', canvas, title = document.title || 'The game', onQuit, onError } = {}) {
  document.title = title
  if (!canvas) {
    canvas = document.createElement('canvas')
    // On a phone, 100vh would go on below the browser's own bar.
    canvas.style.cssText = 'display: block; width: 100vw; height: 100vh; height: 100dvh'
    canvas.setAttribute('aria-label', title)
    document.body.style.cssText += 'margin: 0; overflow: hidden; background: black'
    document.body.append(canvas)
  }
  // No scrolling, zooming or selecting with a finger that plays.
  canvas.style.cssText += '; touch-action: none; user-select: none; -webkit-user-select: none; -webkit-touch-callout: none'
  const show = (text) => {
    const message = document.createElement('p')
    message.id = 'message'
    message.setAttribute('role', 'alert')
    message.style.cssText = 'position: fixed; inset: 0; margin: 0; display: grid; place-content: center; padding: 2rem; ' +
      'color: white; background: #000c; font: 1rem/1.5 system-ui, sans-serif; text-align: center'
    message.textContent = text
    document.body.append(message)
  }
  return start(canvas, wasmUrl, assets, onQuit ?? (() => show(`${title} has quit. Reload to start again.`)), onError ?? show)
}

/// What `play` does with the canvas it has. One of these is called at most once: `onQuit()` when the game
/// quits, leaving its last frame on the canvas, or `onError(message)` when it cannot go on.
async function start(canvas, wasmUrl, assets, onQuit, onError) {
  let running = true
  let speaker = null
  const input = new AbortController()
  const stop = (error) => {
    if (!running) return
    running = false
    input.abort()
    speaker?.close()
    console.error(error)
    // A trap says only "unreachable".
    onError(error instanceof WebAssembly.RuntimeError ? `${wasmUrl} crashed: ${error.message}` : error?.message ?? String(error))
  }
  try {
    const query = new URLSearchParams(location.search)
    const frozen = frozenTime(query)
    const seed = chooseSeed(query)
    if (!navigator.gpu) {
      throw new Error(isSecureContext
        ? 'This browser does not support WebGPU, or has it turned off.'
        : 'WebGPU needs https:// or localhost.')
    }
    const adapter = await navigator.gpu.requestAdapter()
    if (!adapter) throw new Error('WebGPU found no usable graphics adapter.')
    const device = await adapter.requestDevice()
    device.lost.then(({ message }) => stop(new Error(`The graphics device was lost. Reload to try again. ${message}`)))
    device.addEventListener('uncapturederror', ({ error }) => stop(error))

    const game = await GameModule.load(wasmUrl, assets, frozen ?? 0, seed)
    const context = canvas.getContext('webgpu')
    const renderer = new Renderer(device, context, navigator.gpu.getPreferredCanvasFormat(), game.setup(),
      (message) => stop(new Error(message)))

    // Live, like `size`.
    const area = {
      get width() { return size.width },
      get height() { return size.height },
      get pixelWidth() { return canvas.width },
      get pixelHeight() { return canvas.height },
    }
    // A page that stands still makes no sound.
    speaker = frozen === null ? new Speaker() : null
    for (const type of ['keydown', 'mousedown', 'mouseup', 'touchend']) window.addEventListener(type, () => speaker?.touch(), { signal: input.signal })
    document.addEventListener('visibilitychange', () => speaker?.hide(document.hidden), { signal: input.signal })
    let requested = false
    let updated = false
    let pointerHidden = false
    input.signal.addEventListener('abort', () => { canvas.style.cursor = '' })
    /// Draws the game as it is. Returns whether it has quit.
    const draw = () => {
      const picture = game.draw(area, (commands, bytes) => renderer.runCommands(commands, bytes), (view, bytes) => speaker?.runCommands(view, bytes))
      renderer.render(picture)
      if (picture.fullScreen !== 0) fillScreen(canvas, picture.fullScreen === 1)
      if (picture.pointerHidden !== pointerHidden) {
        pointerHidden = picture.pointerHidden
        canvas.style.cursor = pointerHidden ? 'none' : ''
      }
      return picture.quit
    }
    const frame = (now) => {
      requested = false
      if (!running) return
      try {
        if (size.width > 0 && size.height > 0) {
          if (frozen === null) game.readPads(document.hasFocus())
          game.update(frozen === null ? now / 1000 : 0, area)
          updated = true
          if (draw()) {
            running = false
            input.abort()
            speaker?.close()
            game.close()
            onQuit()
            return
          }
        }
      } catch (error) {
        stop(error)
        return
      }
      if (frozen === null) schedule()
    }
    const schedule = () => {
      if (requested || !running) return
      requested = true
      requestAnimationFrame(frame)
    }
    // A new size empties the canvas, so it is drawn again at once, without an update. The first report
    // comes before there is anything to draw, and starts the loop.
    const size = trackSize(canvas, device.limits.maxTextureDimension2D, () => {
      if (!running) return
      try {
        if (updated && size.width > 0 && size.height > 0) draw()
      } catch (error) {
        stop(error)
        return
      }
      schedule()
    })
    // Input asks for a frame too, for when the time is frozen.
    forwardInput(canvas, game, input.signal, schedule)
  } catch (error) {
    stop(error)
  }
}
