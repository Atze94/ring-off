// Drop-in replacement for worker_threads.Worker on armv7, where this Node
// build crashes with SIGILL as soon as a worker thread is started.
// Uses a child Node process with the standard IPC channel instead and
// respawns it if it exits unexpectedly.
import { spawn } from 'child_process'
import { EventEmitter } from 'events'
import path from 'path'

export class ChildWorker extends EventEmitter {
    constructor(filename, options = {}) {
        super()
        this._filename = path.resolve(process.cwd(), filename)
        this._options = options
        this._terminated = false
        this._respawnTimer = null
        this._spawn()
    }

    _spawn() {
        const env = { ...process.env }
        if (this._options.workerData !== undefined) {
            env.RING_OFF_WORKER_DATA = JSON.stringify(this._options.workerData)
        }
        const child = spawn(process.execPath, [this._filename], {
            cwd: process.cwd(),
            env,
            stdio: ['ignore', 'inherit', 'inherit', 'ipc']
        })
        this._child = child
        child.on('message', (msg) => this.emit('message', msg))
        child.on('error', (err) => this.emit('error', err))
        child.on('exit', (code, signal) => {
            if (this._child !== child) return
            this.emit('exit', code)
            if (!this._terminated) {
                this._respawnTimer = setTimeout(() => {
                    if (!this._terminated) this._spawn()
                }, 2000)
            }
        })
    }

    postMessage(msg) {
        if (this._child && this._child.connected) {
            this._child.send(msg)
        }
    }

    terminate() {
        this._terminated = true
        if (this._respawnTimer) clearTimeout(this._respawnTimer)
        if (this._child) {
            try { this._child.kill() } catch {}
        }
        return Promise.resolve(0)
    }
}

export default ChildWorker
