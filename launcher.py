import os
import socket
import threading
import webbrowser


def main():
    os.environ["ARENA_PLAYER"] = "1"
    os.environ["DB_ENGINE"] = "sqlite"

    import uvicorn
    from twenty.api import app

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        try:
            listener.bind(("127.0.0.1", 8401))
        except OSError:
            listener.bind(("127.0.0.1", 0))
        listener.listen(128)
        address = f"http://127.0.0.1:{listener.getsockname()[1]}/"
        server = uvicorn.Server(uvicorn.Config(app, log_level="warning", access_log=False, proxy_headers=False))

        def open_when_ready():
            while not server.started and not server.should_exit:
                threading.Event().wait(0.1)
            if server.started:
                print(f"Arena is running at {address}", flush=True)
                print("Close this window or press Ctrl+C to stop the game.", flush=True)
                webbrowser.open(address)

        threading.Thread(target=open_when_ready, daemon=True).start()
        server.run(sockets=[listener])


if __name__ == "__main__":
    main()
