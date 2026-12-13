# SPDX-License-Identifier: GPL-3.0-or-later
"""Two Blender windows at once, each with its own MCP port.

The Blender Lab MCP add-on starts its server on the port in its preferences (9877 for Home
Planner). On Windows a second Blender can bind the same port without an error, and then
nobody knows which window answers. So at start-up Home Planner checks, with this window's
own server stopped, whether another window answers on that port. If one does, this window
starts the MCP server on the next free port (9878, 9879 ...) instead. The preferences are not
changed, so the next first window uses 9877 again.

The chat client has one connection per port (blender-1 on 9877, blender-2 on 9878 ...);
hp.connection() says which file and port a connection reaches.
"""

import importlib
import socket

import bpy

HOST = "127.0.0.1"
MAX_EXTRA = 4
state = {"port": None, "moved_from": None, "error": ""}


def _mcp():
    """The MCP add-on's package, or None if it is not enabled."""
    for name in bpy.context.preferences.addons.keys():
        if name.endswith(".mcp") or name == "blender_mcp":
            try:
                pkg = importlib.import_module(name)
                importlib.import_module(name + ".mcp_to_blender_server")
                return pkg
            except ImportError:
                continue
    return None


def answers(port, host=HOST):
    """Does something listen on port?"""
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(0.2)
    try:
        return s.connect_ex((host, port)) == 0
    finally:
        s.close()


def free_port(start, taken=answers):
    """The first port after start that nothing answers on."""
    for p in range(start + 1, start + 1 + MAX_EXTRA):
        if not taken(p):
            return p
    return None


_tries = {"n": 0}


def _check():
    """Timer, once at start-up: start (or move) this window's MCP server on a port that no other
    window has. If the MCP add-on already started on the wanted port, stop it for a moment: if
    the port still answers, another window has it."""
    pkg = _mcp()
    if pkg is None:                       # the MCP add-on may load after Home Planner
        _tries["n"] += 1
        return 0.25 if _tries["n"] < 40 else None
    server = pkg.mcp_to_blender_server
    prefs = bpy.context.preferences.addons[pkg.__name__].preferences
    try:
        timer = getattr(pkg, "_autostart_timer", None)
        pending = timer is not None and bpy.app.timers.is_registered(timer)
        was_running = server.is_running()
        if not (pending or was_running):  # auto start is off: the person starts it by hand
            return None
        if pending:
            bpy.app.timers.unregister(timer)
        if was_running:
            server.stop()
        want = prefs.port
        port = want
        if answers(want, prefs.host):
            port = free_port(want)
            if port is None:
                state["error"] = "Ports %d-%d are all in use" % (want, want + MAX_EXTRA)
                return None
            state["moved_from"] = want
        server.start(prefs.host, port)
        run = importlib.import_module(pkg.__name__ + ".execute_interactive").run
        if not bpy.app.timers.is_registered(run):
            bpy.app.timers.register(run, first_interval=server.TIMER_INTERVAL_ACTIVE, persistent=True)
        state.update(port=port, error="")
    except Exception as ex:  # noqa: BLE001  (shown in the panel)
        state["error"] = str(ex)
    return None


def register():
    if not bpy.app.background:
        bpy.app.timers.register(_check, first_interval=0.1, persistent=True)


def unregister():
    if bpy.app.timers.is_registered(_check):
        bpy.app.timers.unregister(_check)


def label():
    """One line for the panel."""
    if state["error"]:
        return "MCP: " + state["error"]
    if state["port"] is None:
        return ""
    if state["moved_from"]:
        return "MCP port %d (second window; %d is taken)" % (state["port"], state["moved_from"])
    return "MCP port %d" % state["port"]
