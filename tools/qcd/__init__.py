"""Lattice QCD thermodynamics tools exposed by the MCP server.

__all__ lists the functions the mcp_server wrapper registers as MCP tools.
Every name carries a qcd/hrg token so it cannot be confused with tools on
the other HEP-KE servers (e.g. the cosmology "equation of state" w).
"""

from .qcd_tools import (
    compute_hrg_baryon_cumulants,
    compute_hrg_thermodynamics,
    compute_qcd_eos,
    compute_qcd_running_coupling,
    describe_qcd_thermodynamics,
    plot_hrg_baryon_cumulants,
    plot_qcd_eos,
    plot_qcd_speed_of_sound,
)

__all__ = [
    "describe_qcd_thermodynamics",
    "compute_qcd_eos",
    "compute_hrg_thermodynamics",
    "plot_qcd_eos",
    "plot_qcd_speed_of_sound",
    "compute_hrg_baryon_cumulants",
    "plot_hrg_baryon_cumulants",
    "compute_qcd_running_coupling",
]
