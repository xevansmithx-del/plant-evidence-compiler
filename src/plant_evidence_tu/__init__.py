"""ToolUniverse plugin package for Plant Evidence Compiler.

The module intentionally has no eager ToolUniverse import. Installing the base
package therefore remains lightweight; ToolUniverse imports the sibling tool
module only when the optional ``tooluniverse`` extra is installed and plugin
discovery runs.
"""

__all__: tuple[str, ...] = ()
