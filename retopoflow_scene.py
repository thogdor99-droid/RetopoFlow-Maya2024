"""Operations on mesh display state shared by the panel and Maya smoke tests."""


def clear_stamped_meshes(cmds, stamp):
    plugs = cmds.ls("*." + stamp, recursive=True, long=True) or []
    for plug in plugs:
        shape = plug.rsplit(".", 1)[0]
        if not cmds.objExists(plug) or cmds.nodeType(shape) != "mesh":
            continue
        for attr, value in (("backfaceCulling", 3), ("overrideShading", True),
                            ("overrideEnabled", False)):
            target = shape + "." + attr
            if cmds.getAttr(target, settable=True):
                cmds.setAttr(target, value)
        if not cmds.referenceQuery(shape, isNodeReferenced=True):
            cmds.deleteAttr(shape, attribute=stamp)
