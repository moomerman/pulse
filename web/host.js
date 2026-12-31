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
// Everything about the picture comes from the module (src/web/web.blood): shader, vertex layout, triangles,
// uniform contents, clear colour. This file owns the canvas, the GPU objects and the clock.

/// `Op` in web.blood.
const OPEN = 0, UPDATE = 1, DRAW = 2, CLOSE = 3

/// The module and its memory. After an exception the instance must not be used again.
class GameModule {
  /// `start` is the game's time in its first update, in seconds. `seed` is a BigInt.
  static async load(url, start, seed) {
    const response = await fetch(url)
    if (!response.ok) throw new Error(`${url}: HTTP ${response.status}. Has it been built?`)
    // Not instantiateStreaming, which insists on the server sending application/wasm.
    const { instance } = await WebAssembly.instantiate(await response.arrayBuffer(), {})
      .catch((error) => { throw new Error(`${url}: ${error.message}`) })
    return new GameModule(url, instance.exports, start, seed)
  }

  constructor(url, exports, start, seed) {
    this.url = url
    this.exports = exports
    exports.__wasm_call_ctors?.()
    this.callPtr = this.alloc(72)
    this.keyCode = this.alloc(32)
    this.uniform = null
    this.vertices = { ptr: 0, bytes: 0 }
    this.indices = { ptr: 0, bytes: 0 }
    // `Call` in web.blood. `call` writes the fields before `page`, and `time`; `web_game` writes `page`.
    this.bytes(this.callPtr, 72).fill(0)
    const view = this.callView()
    view.setBigUint64(24, seed, true)
    view.setUint32(40, document.hasFocus() ? 1 : 0, true)
    this.call(OPEN, start, 0, 0, 1)
    this.handle = this.callView().getBigUint64(16, true)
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
    return new DataView(this.exports.memory.buffer, this.callPtr, 72)
  }

  /// Calls the one export that the game itself has, for what depends on the game's type. `time` is in seconds.
  /// The area is in points (CSS pixels) with `scale` pixels each.
  call(op, time, width, height, scale) {
    const view = this.callView()
    view.setUint32(0, op, true)
    view.setFloat32(4, width, true)
    view.setFloat32(8, height, true)
    view.setFloat32(12, scale, true)
    view.setFloat64(32, time, true)
    this.check(this.exports.web_game(this.callPtr), 'web_game')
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
    this.check(this.exports.web_shader(text, shaderBytes), 'web_shader')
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

  /// Moves the game on to `now`, in seconds from any start.
  update(now, width, height, scale) {
    this.call(UPDATE, now, width, height, scale)
  }

  close() {
    this.call(CLOSE, 0, 0, 0, 1)
  }

  /// Draws the game as it is, which does not change it. The arrays are views: see `bytes`.
  draw(width, height, scale) {
    this.call(DRAW, 0, width, height, scale)
    // `Call.picture`, a `FrameInfo` in web.blood.
    const info = this.callPtr + 44
    const [vertexFloats, indexCount] = new Uint32Array(this.exports.memory.buffer, info, 2)
    const [r, g, b, a] = new Float32Array(this.exports.memory.buffer, info + 8, 4)
    const [quit] = new Uint32Array(this.exports.memory.buffer, info + 24, 1)
    this.reserve(this.vertices, vertexFloats * 4)
    this.reserve(this.indices, indexCount * 4)
    this.check(this.exports.web_copy(this.handle, this.vertices.ptr, vertexFloats,
      this.indices.ptr, indexCount, this.uniform.ptr, this.uniform.bytes / 4), 'web_copy')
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

/// The browser's counterpart of src/pulse/renderer.blood.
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

    const module = device.createShaderModule({ label: 'pulse', code: setup.shader })
    this.pipeline = device.createRenderPipeline({
      label: 'pulse',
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
      label: 'pulse screen',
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
/// - `canvas`: an element of the page. Otherwise the game fills the page with one of its own.
/// - `title`: the game's name, for the tab, messages and screen readers. Otherwise the page's `<title>`.
/// - `onQuit()`, `onError(message)`: called at most once, instead of showing a message.
export function play(wasmUrl, { canvas, title = document.title || 'The game', onQuit, onError } = {}) {
  document.title = title
  if (!canvas) {
    canvas = document.createElement('canvas')
    canvas.style.cssText = 'display: block; width: 100vw; height: 100vh'
    canvas.setAttribute('aria-label', title)
    document.body.style.cssText += 'margin: 0; overflow: hidden; background: black'
    document.body.append(canvas)
  }
  const show = (text) => {
    const message = document.createElement('p')
    message.id = 'message'
    message.setAttribute('role', 'alert')
    message.style.cssText = 'position: fixed; inset: 0; margin: 0; display: grid; place-content: center; padding: 2rem; ' +
      'color: white; background: #000c; font: 1rem/1.5 system-ui, sans-serif; text-align: center'
    message.textContent = text
    document.body.append(message)
  }
  return start(canvas, wasmUrl, onQuit ?? (() => show(`${title} has quit. Reload to start again.`)), onError ?? show)
}

/// What `play` does with the canvas it has. One of these is called at most once: `onQuit()` when the game
/// quits, leaving its last frame on the canvas, or `onError(message)` when it cannot go on.
async function start(canvas, wasmUrl, onQuit, onError) {
  let running = true
  const input = new AbortController()
  const stop = (error) => {
    if (!running) return
    running = false
    input.abort()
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

    const game = await GameModule.load(wasmUrl, frozen ?? 0, seed)
    const context = canvas.getContext('webgpu')
    const renderer = new Renderer(device, context, navigator.gpu.getPreferredCanvasFormat(), game.setup())

    let requested = false
    let updated = false
    /// Draws the game as it is. Returns whether it has quit.
    const draw = () => {
      const picture = game.draw(size.width, size.height, canvas.width / size.width)
      renderer.render(picture)
      return picture.quit
    }
    const frame = (now) => {
      requested = false
      if (!running) return
      try {
        if (size.width > 0 && size.height > 0) {
          game.update(frozen === null ? now / 1000 : 0, size.width, size.height, canvas.width / size.width)
          updated = true
          if (draw()) {
            running = false
            input.abort()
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
