"""Compatibility interface for the original block runner, using the unified kernel."""
from revision_engine import compile_kernel,exposure_projection,run as _run
def run(*args,**kwargs):return _run(*args,**kwargs)[:3]
