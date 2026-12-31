// Runs a pulse game (src/web/web.blood) in a page: passes on the page's input, asks for a frame per
// animation frame, and draws it with the browser's WebGPU.
//
// Everything about the picture comes from the module: shader, vertex layout, triangles, uniform
// contents, clear colour. This file owns the canvas, the GPU objects and the clock.

/// The module and its memory. After an exception the instance must not be used again.
class GameModule {
  static async load(url) {
    const response = await fetch(url)
    if (!response.ok) throw new Error(`${url}: HTTP ${response.status}. Has it been built?`)
    // Not instantiateStreaming, which insists on the server sending application/wasm.
    const { instance } = await WebAssembly.instantiate(await response.arrayBuffer(), {})
    return new GameModule(instance.exports)
  }

  constructor(exports) {
    this.exports = exports
    exports.__wasm_call_ctors?.()
    this.frameOut = this.alloc(28)
    this.keyCode = this.alloc(32)
    this.uniform = null
    this.vertices = { ptr: 0, bytes: 0 }
    this.indices = { ptr: 0, bytes: 0 }
    this.handle = exports.web_open()
    if (this.handle === 0n) throw new Error('scene.wasm: web_open failed')
  }

  alloc(bytes) {
    const ptr = this.exports.blood_alloc(bytes, 16) >>> 0
    if (ptr === 0) throw new Error('scene.wasm: out of memory')
    return ptr
  }

  /// A view of module memory. Good only until the next call into the module, which may grow memory.
  bytes(ptr, length) {
    return new Uint8Array(this.exports.memory.buffer, ptr, length)
  }

  /// `Setup` in web.blood, with the shader's text in place of its length.
  setup() {
    const ptr = this.alloc(24)
    this.exports.web_setup(ptr)
    const [shaderBytes, vertexStride, positionOffset, colorOffset, uniformBytes, samples] =
      new Uint32Array(this.exports.memory.buffer, ptr, 6)
    this.exports.blood_free(ptr, 24)

    const text = this.alloc(shaderBytes)
    if (!this.exports.web_shader(text, shaderBytes)) throw new Error('scene.wasm: web_shader failed')
    const shader = new TextDecoder().decode(this.bytes(text, shaderBytes))
    this.exports.blood_free(text, shaderBytes)

    this.uniform = { ptr: this.alloc(uniformBytes), bytes: uniformBytes }
    return { shader, vertexStride, positionOffset, colorOffset, uniformBytes, samples }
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

  /// Runs the game for one frame at `time` seconds, on an area in points (CSS pixels) with `scale` pixels
  /// each. The arrays are views: see `bytes`.
  frame(time, width, height, scale) {
    if (!this.exports.web_frame(this.handle, time, width, height, scale, this.frameOut)) {
      throw new Error('scene.wasm: web_frame failed')
    }
    // `FrameInfo` in web.blood.
    const [vertexFloats, indexCount] = new Uint32Array(this.exports.memory.buffer, this.frameOut, 2)
    const [r, g, b, a] = new Float32Array(this.exports.memory.buffer, this.frameOut + 8, 4)
    const [quit] = new Uint32Array(this.exports.memory.buffer, this.frameOut + 24, 1)
    this.reserve(this.vertices, vertexFloats * 4)
    this.reserve(this.indices, indexCount * 4)
    const copied = this.exports.web_copy(this.handle, this.vertices.ptr, vertexFloats,
      this.indices.ptr, indexCount, this.uniform.ptr, this.uniform.bytes / 4)
    if (!copied) throw new Error('scene.wasm: web_copy failed')
    return {
      quit: quit !== 0,
      clear: { r, g, b, a },
      indexCount,
      vertices: this.bytes(this.vertices.ptr, vertexFloats * 4),
      indices: this.bytes(this.indices.ptr, indexCount * 4),
      uniform: this.bytes(this.uniform.ptr, this.uniform.bytes),
    }
  }
}

/// The browser's counterpart of src/draw2d/renderer.blood.
class Renderer {
  constructor(device, context, format, setup) {
    this.device = device
    this.context = context
    this.format = format
    this.samples = setup.samples
    this.msaa = null
    this.vertices = null
    this.indices = null
    // Opaque, like the native window. The preferred format is never an `-srgb` one, so the module's
    // sRGB colours are stored unchanged.
    context.configure({ device, format, alphaMode: 'opaque' })

    const module = device.createShaderModule({ label: 'draw2d', code: setup.shader })
    this.pipeline = device.createRenderPipeline({
      label: 'draw2d',
      layout: 'auto',
      vertex: {
        module,
        entryPoint: 'vs_main',
        buffers: [{
          arrayStride: setup.vertexStride,
          attributes: [
            { shaderLocation: 0, offset: setup.positionOffset, format: 'float32x2' },
            { shaderLocation: 1, offset: setup.colorOffset, format: 'float32x4' },
          ],
        }],
      },
      fragment: {
        module,
        entryPoint: 'fs_main',
        targets: [{
          format,
          // As `wgpu.alpha_blend`.
          blend: {
            color: { operation: 'add', srcFactor: 'src-alpha', dstFactor: 'one-minus-src-alpha' },
            alpha: { operation: 'add', srcFactor: 'one', dstFactor: 'one-minus-src-alpha' },
          },
        }],
      },
      primitive: { topology: 'triangle-list' },
      multisample: { count: setup.samples },
    })
    this.uniform = device.createBuffer({
      label: 'draw2d screen',
      size: setup.uniformBytes,
      usage: GPUBufferUsage.UNIFORM | GPUBufferUsage.COPY_DST,
    })
    this.group = device.createBindGroup({
      layout: this.pipeline.getBindGroupLayout(0),
      entries: [{ binding: 0, resource: { buffer: this.uniform } }],
    })
  }

  /// `buffer` if it holds `bytes`, otherwise a new one with room to spare.
  fit(buffer, bytes, usage, label) {
    if (buffer && buffer.size >= bytes) return buffer
    buffer?.destroy()
    return this.device.createBuffer({ label, size: Math.max(bytes * 2, 16384), usage: usage | GPUBufferUsage.COPY_DST })
  }

  /// Stretches the frame over the whole canvas, however many pixels that has.
  render(frame) {
    const target = this.context.getCurrentTexture()
    if (this.msaa?.width !== target.width || this.msaa?.height !== target.height) {
      this.msaa?.destroy()
      this.msaa = this.device.createTexture({
        label: 'draw2d msaa',
        size: [target.width, target.height],
        format: this.format,
        sampleCount: this.samples,
        usage: GPUTextureUsage.RENDER_ATTACHMENT,
      })
    }
    const queue = this.device.queue
    this.vertices = this.fit(this.vertices, frame.vertices.byteLength, GPUBufferUsage.VERTEX, 'draw2d vertices')
    this.indices = this.fit(this.indices, frame.indices.byteLength, GPUBufferUsage.INDEX, 'draw2d indices')
    queue.writeBuffer(this.uniform, 0, frame.uniform)
    queue.writeBuffer(this.vertices, 0, frame.vertices)
    queue.writeBuffer(this.indices, 0, frame.indices)

    const encoder = this.device.createCommandEncoder()
    const pass = encoder.beginRenderPass({
      colorAttachments: [{
        view: this.msaa.createView(),
        resolveTarget: target.createView(),
        clearValue: frame.clear,
        loadOp: 'clear',
        storeOp: 'discard',
      }],
    })
    if (frame.indexCount > 0) {
      pass.setPipeline(this.pipeline)
      pass.setBindGroup(0, this.group)
      pass.setVertexBuffer(0, this.vertices)
      pass.setIndexBuffer(this.indices, 'uint32')
      pass.drawIndexed(frame.indexCount)
    }
    pass.end()
    queue.submit([encoder.finish()])
  }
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

/// Passes the page's keyboard, mouse and wheel to the game until `signal` aborts, and calls `onInput` after
/// each. The game sees them in its next frame.
function forwardInput(canvas, game, signal, onInput) {
  const { exports, handle } = game
  const listen = (target, type, handler, options) =>
    target.addEventListener(type, (event) => { handler(event); onInput() }, { signal, ...options })

  listen(window, 'keydown', (event) => {
    const shortcut = event.ctrlKey || event.metaKey || event.altKey
    // These would scroll the page.
    if (!shortcut && /^(Space|Arrow.*)$/.test(event.code)) event.preventDefault()
    if (!event.repeat) game.key(event.code, 1)
    // A `key` of one character is text; others are names such as "Enter".
    const [char, ...rest] = event.key
    if (rest.length === 0 && !event.ctrlKey && !event.metaKey) exports.web_char(handle, char.codePointAt(0))
  })
  listen(window, 'keyup', (event) => {
    game.key(event.code, 0)
    // macOS does not report keys released while Command is down.
    if (event.key === 'Meta') exports.web_blur(handle)
  })
  listen(window, 'blur', () => exports.web_blur(handle))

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
  listen(canvas, 'contextmenu', (event) => event.preventDefault())
  // How far one step of a wheel scrolls, in pixels, lines and pages. Browsers differ; this is close.
  const step = [100, 3, 1]
  listen(canvas, 'wheel', (event) => {
    event.preventDefault()
    exports.web_scroll(handle, -event.deltaX / step[event.deltaMode], -event.deltaY / step[event.deltaMode])
  }, { passive: false })
}

/// Seconds from `?t=`, or null to run the clock.
function frozenTime() {
  const text = new URLSearchParams(location.search).get('t')
  if (text === null) return null
  const t = Number(text)
  if (text.trim() === '' || !(t >= 0 && t < 1e9)) throw new Error(`?t= needs a number of seconds, not "${text}"`)
  return t
}

/// Runs the game in `canvas`. One of these is called at most once: `onQuit()` when the game quits, leaving
/// its last frame on the canvas, or `onError(message)` when it cannot go on.
export async function start(canvas, wasmUrl, onQuit, onError) {
  let running = true
  const input = new AbortController()
  const stop = (error) => {
    if (!running) return
    running = false
    input.abort()
    console.error(error)
    onError(error?.message ?? String(error))
  }
  try {
    const frozen = frozenTime()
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

    const game = await GameModule.load(wasmUrl)
    const context = canvas.getContext('webgpu')
    const renderer = new Renderer(device, context, navigator.gpu.getPreferredCanvasFormat(), game.setup())

    let began = null
    let requested = false
    const draw = (now) => {
      requested = false
      if (!running) return
      began ??= now
      try {
        if (size.width > 0 && size.height > 0) {
          const frame = game.frame(frozen ?? (now - began) / 1000, size.width, size.height, canvas.width / size.width)
          renderer.render(frame)
          if (frame.quit) {
            running = false
            input.abort()
            game.exports.web_close(game.handle)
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
      requestAnimationFrame(draw)
    }
    // The first report comes at once, and starts the loop.
    const size = trackSize(canvas, device.limits.maxTextureDimension2D, schedule)
    // Input asks for a frame too, for when the time is frozen.
    forwardInput(canvas, game, input.signal, schedule)
  } catch (error) {
    stop(error)
  }
}
