# only import if running as a custom node
try:
    import comfy.utils
except ImportError:
    pass
else:
    # Dreamhild adds its verified pure-Python wheel to this isolated process.
    import os
    import sys
    sys.path.insert(0, os.environ['DREAMHILD_GGUF_WHEEL'])
    from .nodes import NODE_CLASS_MAPPINGS
    NODE_DISPLAY_NAME_MAPPINGS = {k:v.TITLE for k,v in NODE_CLASS_MAPPINGS.items()}
    __all__ = ['NODE_CLASS_MAPPINGS', 'NODE_DISPLAY_NAME_MAPPINGS']
