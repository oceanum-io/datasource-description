#!/usr/bin/env python3
"""
Generate Figure 1 for the Taiwan Wave Forecast document.

Left panel: mean significant wave height from the Taiwan 5 km ERA5 hindcast
gridstats (same grid as the forecast parent domain) with depth contours, the
Western Taiwan 1 km nest box and the spectra output sites of both forecast
domains.

Right panel: the Western Taiwan 1 km nest only, with the mean significant wave
height from the Taiwan 1 km ERA5 hindcast gridstats (same grid as the forecast
nest), depth contours and the nest spectra output sites.

Usage:
    python scripts/generate_taiwan_forecast_figure1.py
"""

import cartopy.crs as ccrs
import cartopy.feature as cfeature
import matplotlib.pyplot as plt
import numpy as np
from oceanum.datamesh import Connector

OUTPUT = "figures/taiwan_forecast_figure1_hs_mean.png"
PARENT_STATS = "oceanum_wave_twan5km_era5_gridstats"
NEST_STATS = "oceanum_wave_twan1km_era5_gridstats"
PARENT_SPEC = "oceanum_wave_ec_twan5km_spec"
NEST_SPEC = "oceanum_wave_ec_twan1km_spec"
EXTENT = [116.5, 123.0, 21.0, 26.5]
NEST = [119.25, 120.80, 21.85, 24.60]
CONTOURS = [50, 100, 500, 1000, 2000, 4000]
NEST_CONTOURS = [20, 50, 100, 200, 1000, 2000]
PC = ccrs.PlateCarree()


def site_coords(conn: Connector, datasource: str) -> tuple[np.ndarray, np.ndarray]:
    sites = conn.query(datasource=datasource, variables=["lon", "lat"])
    lon, lat = sites.lon.values.ravel(), sites.lat.values.ravel()
    print(f"{datasource}: {lon.size} sites")
    return lon, lat


def add_gridlines(ax) -> None:
    gl = ax.gridlines(draw_labels=True, linewidth=0.5, color="gray", alpha=0.5, linestyle="--")
    gl.top_labels = False
    gl.right_labels = False


def plot_stats(ax, stats, contours, vmax=None) -> None:
    """Mean Hs with depth contours and land on top."""
    stats.hs_mean.plot(
        ax=ax, transform=PC, cmap="turbo", vmin=0, vmax=vmax,
        cbar_kwargs={
            "label": "Mean Significant Wave Height (m)",
            "orientation": "horizontal", "pad": 0.05, "shrink": 0.8,
        },
    )
    lon2d, lat2d = np.meshgrid(stats.longitude.values, stats.latitude.values)
    cs = ax.contour(
        lon2d, lat2d, stats.depth_mean.values, levels=contours,
        colors="0.4", linewidths=0.5, transform=PC,
    )
    ax.clabel(cs, inline=True, fontsize=8, fmt="%d m")
    ax.add_feature(
        cfeature.GSHHSFeature(scale="h"), facecolor="lightgray",
        edgecolor="black", linewidth=0.5,
    )
    add_gridlines(ax)


def main() -> None:
    conn = Connector()
    parent = conn.query(datasource=PARENT_STATS, variables=["hs_mean", "depth_mean"])
    nest = conn.query(datasource=NEST_STATS, variables=["hs_mean", "depth_mean"])
    par_lon, par_lat = site_coords(conn, PARENT_SPEC)
    nest_lon, nest_lat = site_coords(conn, NEST_SPEC)
    x0, x1, y0, y1 = NEST

    fig, (ax1, ax2) = plt.subplots(
        1, 2, figsize=(16, 10), subplot_kw={"projection": PC},
        gridspec_kw={"wspace": 0.12, "width_ratios": [1.45, 1]},
    )

    # Left panel: Taiwan 5 km parent domain
    plot_stats(ax1, parent, CONTOURS)
    ax1.scatter(
        par_lon, par_lat, s=20, c="black", marker=".", linewidths=0,
        transform=PC, zorder=5, label=f"Taiwan 5 km (n={par_lon.size})",
    )
    ax1.scatter(
        nest_lon, nest_lat, s=12, c="blue", marker=".", linewidths=0,
        transform=PC, zorder=5, label=f"Western Taiwan 1 km (n={nest_lon.size})",
    )
    ax1.plot(
        [x0, x1, x1, x0, x0], [y0, y0, y1, y1, y0], color="blue", linewidth=2,
        transform=PC, zorder=4,
    )
    ax1.set_extent(EXTENT, crs=PC)
    ax1.set_title("(a) Taiwan 5 km", fontsize=12)
    ax1.legend(loc="lower right", fontsize=8, title="Spectra output sites", title_fontsize=8)

    # Right panel: Western Taiwan 1 km nest
    plot_stats(ax2, nest, NEST_CONTOURS)
    ax2.scatter(
        nest_lon, nest_lat, s=40, c="black", marker=".", linewidths=0,
        transform=PC, zorder=5, label=f"Spectra output sites (n={nest_lon.size})",
    )
    ax2.set_extent(NEST, crs=PC)
    for spine in ax2.spines.values():
        spine.set_edgecolor("blue")
        spine.set_linewidth(2)
    ax2.set_title("(b) Western Taiwan 1 km", fontsize=12)
    ax2.legend(loc="lower left", fontsize=8)

    fig.savefig(OUTPUT, dpi=200, bbox_inches="tight", facecolor="white")
    print(f"Saved {OUTPUT}")


if __name__ == "__main__":
    main()
