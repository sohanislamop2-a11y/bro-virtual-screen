#!/usr/bin/env python3
"""Send one command to Blender MCP addon socket (127.0.0.1:9876).
Usage:
  mcp_client.py get_scene_info
  mcp_client.py execute_code "import bpy; print(len(bpy.data.objects))"
Blender must be running in virtual screen with mcp_start.py.
"""
import socket, json, sys

def send(cmd):
    s = socket.socket(); s.settimeout(30); s.connect(("127.0.0.1", 9876))
    s.sendall(json.dumps(cmd).encode())
    data = b""
    while True:
        chunk = s.recv(65536)
        if not chunk:
            break
        data += chunk
        try:
            json.loads(data); break
        except Exception:
            continue
    s.close()
    return json.loads(data)

if __name__ == "__main__":
    typ = sys.argv[1] if len(sys.argv) > 1 else "get_scene_info"
    params = {"code": sys.argv[2]} if typ == "execute_code" and len(sys.argv) > 2 else {}
    print(json.dumps(send({"type": typ, "params": params}), indent=1)[:2000])
