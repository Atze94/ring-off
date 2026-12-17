// Emulates worker_threads' parentPort/workerData inside a child process
// spawned by lib/child-worker.js.
const workerData = process.env.RING_OFF_WORKER_DATA
    ? JSON.parse(process.env.RING_OFF_WORKER_DATA)
    : {}

const parentPort = {
    postMessage(message) {
        if (process.send) {
            process.send(message)
        } else {
            console.log(JSON.stringify(message))
        }
    },
    on(event, listener) {
        if (event === 'message') process.on('message', listener)
    }
}

// Exit together with the parent ring-mqtt process if its IPC channel closes.
process.on('disconnect', () => process.exit(0))

export { parentPort, workerData }
