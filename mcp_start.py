import bpy, addon_utils
addon_utils.enable("blender_mcp", default_set=True, persistent=True)
bpy.ops.wm.save_userpref()
bpy.ops.blendermcp.start_server()
print("MCP server started on 9876, running=", bpy.context.scene.blendermcp_server_running)
