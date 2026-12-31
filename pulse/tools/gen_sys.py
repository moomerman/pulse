"""Generate src/wgpu/sys.blood from the pinned webgpu.h.  Usage: python3 -I gen_sys.py HEADER_DIR OUT.blood"""
import re, sys
hd, out = sys.argv[1], sys.argv[2]
t = open(hd + '/webgpu.h').read()
t = re.sub(r'/\*.*?\*/', '', t, flags=re.S); t = re.sub(r'//[^\n]*', '', t)
t = re.sub(r' WGPU_(STRUCTURE|ENUM|FUNCTION|OBJECT)_ATTRIBUTE', '', t)

STRUCTS = """StringView ChainedStruct Future Color Extent3D Origin3D
RequestAdapterCallbackInfo RequestDeviceCallbackInfo DeviceLostCallbackInfo UncapturedErrorCallbackInfo BufferMapCallbackInfo
InstanceLimits InstanceDescriptor RequestAdapterOptions QueueDescriptor DeviceDescriptor AdapterInfo Limits
ShaderModuleDescriptor ShaderSourceWGSL BufferDescriptor TextureDescriptor TextureViewDescriptor SamplerDescriptor
BufferBindingLayout SamplerBindingLayout TextureBindingLayout StorageTextureBindingLayout BindGroupLayoutEntry
BindGroupLayoutDescriptor BindGroupEntry BindGroupDescriptor PipelineLayoutDescriptor
ConstantEntry VertexAttribute VertexBufferLayout VertexState PrimitiveState StencilFaceState DepthStencilState MultisampleState
BlendComponent BlendState ColorTargetState FragmentState RenderPipelineDescriptor
CommandEncoderDescriptor CommandBufferDescriptor RenderPassColorAttachment RenderPassDepthStencilAttachment PassTimestampWrites RenderPassDescriptor
TexelCopyTextureInfo TexelCopyBufferLayout TexelCopyBufferInfo
SurfaceDescriptor SurfaceSourceMetalLayer SurfaceSourceXlibWindow SurfaceSourceWaylandSurface SurfaceSourceWindowsHWND
SurfaceCapabilities SurfaceConfiguration SurfaceTexture""".split()
ENUMS = """SType TextureFormat VertexFormat LoadOp StoreOp BlendFactor BlendOperation CallbackMode PrimitiveTopology CullMode FrontFace
IndexFormat VertexStepMode MapAsyncStatus RequestAdapterStatus RequestDeviceStatus BufferBindingType SurfaceGetCurrentTextureStatus
PresentMode CompositeAlphaMode Status ErrorType DeviceLostReason PowerPreference BackendType AdapterType FeatureLevel TextureDimension TextureViewDimension
TextureAspect SamplerBindingType TextureSampleType StorageTextureAccess FilterMode AddressMode MipmapFilterMode OptionalBool CompareFunction StencilOperation""".split()
FLAGS = "BufferUsage TextureUsage ShaderStage ColorWriteMask MapMode".split()
FUNCS = """CreateInstance InstanceRequestAdapter InstanceCreateSurface InstanceProcessEvents InstanceRelease
AdapterRequestDevice AdapterGetInfo AdapterGetLimits AdapterRelease AdapterInfoFreeMembers
DeviceGetQueue DeviceGetLimits DeviceCreateShaderModule DeviceCreateBuffer DeviceCreateTexture DeviceCreateSampler
DeviceCreateBindGroupLayout DeviceCreateBindGroup DeviceCreatePipelineLayout DeviceCreateRenderPipeline DeviceCreateCommandEncoder DeviceDestroy DeviceRelease
QueueSubmit QueueRelease
BufferMapAsync BufferGetConstMappedRange BufferGetSize BufferUnmap BufferDestroy BufferRelease
TextureCreateView TextureGetWidth TextureGetHeight TextureGetFormat TextureDestroy TextureRelease TextureViewRelease SamplerRelease ShaderModuleRelease
BindGroupLayoutRelease BindGroupRelease PipelineLayoutRelease RenderPipelineRelease
CommandEncoderBeginRenderPass CommandEncoderCopyTextureToBuffer CommandEncoderCopyBufferToBuffer CommandEncoderFinish CommandEncoderRelease CommandBufferRelease
RenderPassEncoderSetPipeline RenderPassEncoderSetVertexBuffer RenderPassEncoderSetIndexBuffer
RenderPassEncoderSetViewport RenderPassEncoderSetScissorRect RenderPassEncoderSetBlendConstant
RenderPassEncoderDraw RenderPassEncoderDrawIndexed RenderPassEncoderEnd RenderPassEncoderRelease
SurfaceGetCapabilities SurfaceCapabilitiesFreeMembers SurfaceConfigure SurfaceGetCurrentTexture SurfacePresent SurfaceUnconfigure SurfaceRelease""".split()

HANDLES = re.findall(r'typedef struct WGPU\w+Impl\* WGPU(\w+);', t)
ALL_ENUMS = set(re.findall(r'typedef enum WGPU(\w+) \{', t))
ALL_FLAGS = set(re.findall(r'typedef WGPUFlags WGPU(\w+);', t))
ALL_STRUCTS = set(re.findall(r'typedef struct WGPU(\w+) \{', t))
CB = {  # C function-pointer typedef -> Blood fn type (by-value struct params need `move`)
    'RequestAdapterCallback': 'AdapterCallback', 'RequestDeviceCallback': 'DeviceCallback',
    'BufferMapCallback': 'MapCallback', 'DeviceLostCallback': 'LostCallback', 'UncapturedErrorCallback': 'ErrorCallback'}
CBTY = {
    'AdapterCallback': 'fn(u32, u64, move StringView, u64, u64) -> ()',
    'DeviceCallback': 'fn(u32, u64, move StringView, u64, u64) -> ()',
    'MapCallback': 'fn(u32, move StringView, u64, u64) -> ()',
    'LostCallback': 'fn(u64, u32, move StringView, u64, u64) -> ()',
    'ErrorCallback': 'fn(u64, u32, move StringView, u64, u64) -> ()'}
RENAME = {'type': 'kind', 'layer': 'metal_layer', 'view': 'texture_view', 'module': 'shader', 'test': 'test_'}

def snake(n):
    s = re.sub(r'(?<=[a-z0-9])(?=[A-Z])', '_', n).lower()
    s = re.sub(r'_(\d)_?d\b', r'_\1d', s)
    return RENAME.get(s, s)
def upper(n):
    if n[0].isdigit(): n = 'D' + n[0] + n[2:]
    return re.sub(r'(?<=[a-z0-9])(?=[A-Z])', '_', n).upper()
def scalar(c):
    c = c.strip()
    p = {'uint32_t': 'u32', 'int32_t': 'i32', 'uint64_t': 'u64', 'uint16_t': 'u16', 'size_t': 'u64', 'float': 'f32', 'double': 'f64', 'WGPUBool': 'u32', 'void': '()', 'char': 'u8'}
    if c in p: return p[c]
    n = c[4:]
    if n in ALL_ENUMS: return 'u32'
    if n in ALL_FLAGS: return 'u64'
    return n
def field_ty(c):
    c = c.replace('WGPU_NULLABLE', '').replace('struct ', '').strip()
    if c.endswith('*'):
        base = c[:-1].replace('const', '').strip()
        if base == 'void': return 'u64'
        return 'std.ffi.Ptr<%s>' % scalar(base)
    n = c[4:]
    if n in CB: return 'std.ffi.CFn<%s>' % CBTY[CB[n]]
    return scalar(c)
def struct_fields(n):
    body = re.search(r'typedef struct WGPU%s \{(.*?)\} WGPU%s;' % (n, n), t, re.S).group(1)
    r = []
    for line in body.split(';'):
        line = ' '.join(line.split())
        if not line: continue
        m = re.match(r'(.*?[\s*])(\w+)$', line)
        r.append((m.group(1).strip(), m.group(2)))
    return r
def zero(c):
    ty = field_ty(c)
    if ty.startswith('std.ffi.Ptr<'): return 'std.ffi.Ptr.null<%s>()' % ty[12:-1]
    if ty.startswith('std.ffi.CFn<'): return 'std.ffi.CFn.null<%s>()' % ty[12:-1]
    if ty in ('u16', 'u32', 'u64', 'i32'): return '0'
    if ty in ('f32', 'f64'): return '0.0'
    if ty in HANDLES: return ty + '.null()'
    return '%s { %s }' % (ty, ', '.join('%s: %s' % (snake(f), zero(k)) for k, f in struct_fields(ty)))
def inits():
    d = {}
    for m in re.finditer(r'#define WGPU_\w+_INIT _wgpu_MAKE_INIT_STRUCT\(WGPU(\w+), \{(.*?)\n\}\)', t, re.S):
        body = m.group(2).replace('\\', '')
        # nested struct init (chain header) -> one CHAIN token carrying its sType
        body = re.sub(r'_wgpu_MAKE_INIT_STRUCT\(WGPUChainedStruct, \{\s*NULL _wgpu_COMMA\s*(\w+) _wgpu_COMMA\s*\}\)', r'CHAIN:\1', body, flags=re.S)
        d[m.group(1)] = [x.strip() for x in body.split('_wgpu_COMMA') if x.strip()]
    return d
INIT = inits()
EV = {}
for n in ALL_ENUMS:
    body = re.search(r'typedef enum WGPU%s \{(.*?)\}' % n, t, re.S).group(1)
    for k, v in re.findall(r'WGPU\w+?_(\w+) = (0x[0-9A-Fa-f]+)', body): EV['WGPU%s_%s' % (n, k)] = int(v, 16)
FV = {k: int(v, 16) for k, v in re.findall(r'static const WGPU\w+ (WGPU\w+) = (0x[0-9A-Fa-f]+);', t)}
for k, expr in re.findall(r'static const WGPU\w+ (WGPU\w+) = (?!0x)([^;]+);', t):
    FV[k] = eval(re.sub(r'WGPU\w+', lambda m: str(FV[m.group(0)]), expr))
NUM = {'WGPU_TRUE': '1', 'WGPU_FALSE': '0', 'WGPU_STRLEN': 'STRLEN', 'NAN': '0.0', 'WGPU_DEPTH_CLEAR_VALUE_UNDEFINED': 'std.f32.NAN',
       'WGPU_WHOLE_SIZE': 'WHOLE_SIZE', 'WGPU_LIMIT_U64_UNDEFINED': 'WHOLE_SIZE'}
def default(c, tok):
    ty = field_ty(c)
    if tok.startswith('CHAIN:'): return 'ChainedStruct { s_type: %s }' % EV[tok[6:]]
    if tok in ('NULL', '_wgpu_STRUCT_ZERO_INIT') or tok.startswith('_wgpu_ENUM_ZERO_INIT'): return zero(c)
    if tok in EV: return str(EV[tok])
    if tok in FV: return '0x%x' % FV[tok]
    if tok in NUM: return NUM[tok]
    if tok.endswith('_UNDEFINED'): return 'U32_UNDEFINED'
    if tok.endswith('_INIT'): return ty + ' {}'
    if ty in ('f32', 'f64'): return str(float(tok.rstrip('f')))
    return str(int(tok, 0))

o = []
w = o.append
w('/// GENERATED by pulse/tools/gen_sys.py from wgpu-native v29.0.1.1 webgpu.h. Do not edit by hand.')
w('/// Raw 1:1 bindings: enums are `u32` constants, flags `u64` constants, C pointers inside structs are')
w('/// `std.ffi.Ptr<T>` (allocate pointees with `wgpu.Mem`), and struct defaults mirror the WGPU_*_INIT macros.')
w('namespace wgpu\n')
w('pub const STRLEN: u64 = 0xffff_ffff_ffff_ffff')
w('pub const WHOLE_SIZE: u64 = 0xffff_ffff_ffff_ffff')
w('pub const U32_UNDEFINED: u32 = 0xffff_ffff\n')
for n in ENUMS:
    body = re.search(r'typedef enum WGPU%s \{(.*?)\}' % n, t, re.S).group(1)
    for k, v in re.findall(r'WGPU%s_(\w+) = (0x[0-9A-Fa-f]+)' % n, body):
        if k != 'Force32': w('pub const %s.%s: u32 = %d' % (n, upper(k), int(v, 16)))
for n in FLAGS:
    for k, v in FV.items():
        if k.startswith('WGPU%s_' % n): w('pub const %s.%s: u64 = 0x%x' % (n, upper(k.split('_', 1)[1]), v))
w('')
used = [h for h in HANDLES if h in 'Instance Adapter Device Queue Surface ShaderModule Buffer Texture TextureView Sampler BindGroupLayout BindGroup PipelineLayout RenderPipeline CommandEncoder CommandBuffer RenderPassEncoder QuerySet'.split()]
for h in used:
    w('@derive(Copy) @repr(transparent) pub struct %s { priv raw: u64 }' % h)
    w('/// NULL, for optional handle *fields*. As a parameter it traps; use `Option<%s>` there.' % h)
    w('pub fn %s.null() -> %s { %s { raw: 0 } }' % (h, h, h))
    w('pub fn %s.from_raw(raw: u64) -> %s needs { std.Unsafe } { %s { raw } }' % (h, h, h))
    w('pub fn %s.is_null(h: %s) -> bool { h.raw == 0 }' % (h, h))
w('')
for n in STRUCTS:
    fs = struct_fields(n); ini = INIT.get(n)
    if ini is not None and len(ini) != len(fs): raise SystemExit('init mismatch ' + n + repr(ini))
    w('@derive(Copy) @repr(C)\npub struct %s {' % n)
    for i, (c, f) in enumerate(fs):
        d = default(c, ini[i]) if ini else zero(c)
        w('    %s: %s = %s' % (snake(f), field_ty(c), d))
    w('}')
w('\n/// The wgpu-native C API. Provide at the root: `provide { std.Unsafe, wgpu.Api, wgpu.CMem } { .. }`.')
w('pub extern service Api {')
def param(p):
    p = ' '.join(p.split()); nullable = 'WGPU_NULLABLE' in p; p = p.replace('WGPU_NULLABLE ', '')
    m = re.match(r'(.*?[\s*])(\w+)$', p); c, name = m.group(1).strip(), snake(m.group(2))
    if c.endswith('*'):
        const = 'const' in c; base = scalar(c[:-1].replace('const', '').strip())
        if not const: return '%s: std.ffi.MutPtr<%s>' % (name, base)
        return '%s: %s' % (name, 'Option<%s>' % base if nullable else base)
    ty = field_ty(c)
    if ty in HANDLES: return '%s: %s' % (name, 'Option<%s>' % ty if nullable else ty)
    if ty in ALL_STRUCTS: return 'move %s: %s' % (name, ty)
    return '%s: %s' % (name, ty)
for n in FUNCS:
    m = re.search(r'WGPU_EXPORT (?:WGPU_NULLABLE )?([\w ]+?\*?) ?wgpu%s\((.*?)\);' % n, t)
    ret, ps = m.group(1).strip(), m.group(2)
    if n == 'QueueSubmit': args = 'queue: Queue, count: u64, @ptr commands: [CommandBuffer]'
    else: args = ', '.join(param(p) for p in ps.split(',')) if ps != 'void' else ''
    if ret == 'void': r = ''
    elif ret.endswith('*'): r = ' -> Option<std.ffi.Ptr<u8>>'
    else:
        r = field_ty(ret); r = ' -> ' + ('Option<%s>' % r if r in HANDLES else r)
    w('    fn %s(%s)%s = "wgpu%s"' % (re.sub(r'(?<=[a-z0-9])(?=[A-Z])', '_', n).lower(), args, r, n))
w('''    /// `data.len()` is the byte count: `[u8]` crosses as exactly `(void const*, size_t)`.
    fn queue_write_buffer(queue: Queue, buffer: Buffer, buffer_offset: u64, data: [u8]) = "wgpuQueueWriteBuffer"
    /// Typed uploads: pass the byte size (`len * 4` / `len * 2`) explicitly. See `wgpu.write_f32`.
    fn queue_write_buffer_f32(queue: Queue, buffer: Buffer, buffer_offset: u64, @ptr data: [f32], bytes: u64) = "wgpuQueueWriteBuffer"
    fn queue_write_buffer_u32(queue: Queue, buffer: Buffer, buffer_offset: u64, @ptr data: [u32], bytes: u64) = "wgpuQueueWriteBuffer"
    fn queue_write_buffer_u16(queue: Queue, buffer: Buffer, buffer_offset: u64, @ptr data: [u16], bytes: u64) = "wgpuQueueWriteBuffer"
    fn queue_write_texture(queue: Queue, destination: TexelCopyTextureInfo, data: [u8], data_layout: TexelCopyBufferLayout, write_size: Extent3D) = "wgpuQueueWriteTexture"
    fn render_pass_encoder_set_bind_group(render_pass_encoder: RenderPassEncoder, group_index: u32, group: Option<BindGroup>, dynamic_offsets_count: u64, @ptr dynamic_offsets: Option<[u32]>) = "wgpuRenderPassEncoderSetBindGroup"
    // wgpu.h extensions
    fn get_version() -> u32 = "wgpuGetVersion"
    fn device_poll(device: Device, wait: u32, submission_index: Option<std.ffi.Ptr<u64>>) -> u32 = "wgpuDevicePoll"
    // Addresses of the Blood callbacks in callbacks.blood
    @c_symbol("blood_wgpu_on_adapter") fn on_adapter_fn() -> std.ffi.CFn<%s>
    @c_symbol("blood_wgpu_on_device") fn on_device_fn() -> std.ffi.CFn<%s>
    @c_symbol("blood_wgpu_on_map") fn on_map_fn() -> std.ffi.CFn<%s>
    @c_symbol("blood_wgpu_on_lost") fn on_lost_fn() -> std.ffi.CFn<%s>
    @c_symbol("blood_wgpu_on_error") fn on_error_fn() -> std.ffi.CFn<%s>
}''' % tuple(CBTY[k] for k in ('AdapterCallback', 'DeviceCallback', 'MapCallback', 'LostCallback', 'ErrorCallback')))
open(out, 'w').write('\n'.join(o) + '\n')
