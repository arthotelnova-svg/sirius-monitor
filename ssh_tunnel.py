#!/usr/bin/env python3
import sys, io, time, socket, threading, logging, os
import paramiko

try:
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')
except AttributeError:
    pass

_log_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tunnel.log')
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s %(message)s',
    datefmt='%d.%m.%Y %H:%M:%S',
    handlers=[
        logging.FileHandler(_log_path, encoding='utf-8'),
        logging.StreamHandler(sys.stderr),
    ],
)
log = logging.getLogger('tunnel')

VPS_HOST     = '193.242.109.68'
VPS_PORT     = 22222
VPS_USER     = 'root'
SSH_KEY_PATH = r'C:\Users\User\Desktop\phone_key'

TUNNELS = [
    (8080, '127.0.0.1', 8080),
    (2222, '127.0.0.1', 22),
]

RECONNECT_DELAY = 15


def _handler(chan, local_host, local_port):
    sock = socket.socket()
    try:
        sock.connect((local_host, local_port))
    except Exception as e:
        log.error(f'[{local_port}] connect failed: {e}')
        chan.close()
        return

    stop = threading.Event()

    def pipe(src, dst):
        try:
            while not stop.is_set():
                data = src.recv(4096)
                if not data:
                    break
                dst.sendall(data)
        except Exception:
            pass
        finally:
            stop.set()

    t1 = threading.Thread(target=pipe, args=(chan, sock), daemon=True)
    t2 = threading.Thread(target=pipe, args=(sock, chan), daemon=True)
    t1.start()
    t2.start()
    t1.join()
    t2.join()
    try: chan.close()
    except Exception: pass
    try: sock.close()
    except Exception: pass


def run_tunnel(remote_port, local_host, local_port):
    while True:
        client = None
        try:
            log.info(f'[{remote_port}] Connecting to VPS...')
            client = paramiko.SSHClient()
            client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            client.connect(VPS_HOST, port=VPS_PORT, username=VPS_USER,
                           key_filename=SSH_KEY_PATH, timeout=15, banner_timeout=15)
            transport = client.get_transport()
            transport.set_keepalive(25)

            def make_handler(lh, lp):
                def handler(chan, origin_host, origin_port):
                    threading.Thread(target=_handler, args=(chan, lh, lp), daemon=True).start()
                return handler

            transport.request_port_forward('', remote_port, handler=make_handler(local_host, local_port))
            log.info(f'[{remote_port}] Tunnel VPS:{remote_port} -> {local_host}:{local_port} active')

            while transport.is_active():
                time.sleep(1)
        except Exception as e:
            log.error(f'[{remote_port}] Error: {e}')
        finally:
            try: client.close()
            except Exception: pass
        log.warning(f'[{remote_port}] Reconnecting in {RECONNECT_DELAY}s...')
        time.sleep(RECONNECT_DELAY)


if __name__ == '__main__':
    log.info('=' * 50)
    log.info('  Sirius SSH Tunnel v2 (separate connections)')
    for rp, lh, lp in TUNNELS:
        log.info(f'  VPS:{rp} -> {lh}:{lp}')
    log.info('=' * 50)
    threads = []
    for remote_port, local_host, local_port in TUNNELS:
        t = threading.Thread(target=run_tunnel, args=(remote_port, local_host, local_port), daemon=False)
        t.start()
        threads.append(t)
    for t in threads:
        t.join()
