"""Reproduce fixed-route geometry, response sensitivity and scheduling tables offline."""

import argparse
import itertools
from pathlib import Path
import pandas as pd
import numpy as np
from pyproj import Geod
from functools import lru_cache

DATA = Path(__file__).resolve().parents[1] / "data"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out-dir", type=Path, default=DATA.parent / "work" / "route_checks"
    )
    output = parser.parse_args().out_dir
    output.mkdir(exist_ok=True, parents=True)
    s, t, u, v = [
        pd.read_csv(
            DATA / (f"Supplementary_Data_S{i}.csv" + (".gz" if i in (2, 4) else ""))
        )
        for i in range(1, 5)
    ]
    assert [len(x) for x in (s, t, u, v)] == [10800, 28872, 2592, 138533]
    assert np.allclose(
        (u.ablation_cost - u.full_cost) * 100 / u.ablation_cost,
        u.complete_gain_pct,
        equal_nan=True,
        atol=0.00001,
    )
    for arm in ("ST-DFSO", "comparator"):
        k = ["case_id", "seed", "goal", "cpu_s", "arm"]
        j = s.assign(arm=s.comparator if arm == "comparator" else arm).merge(
            t, on=k, validate="m:1"
        )
        assert len(j) == 10800
        for col, name, dec in [
            ("VT_h", "time_h", 4),
            ("EC_GJ", "energy_GJ", 3),
            ("MMC", "MMC", 6),
            ("CEV", "CEV", 3),
            ("CC", "CC", 3),
            ("L_nm", "distance_nm", 3),
            ("yaw_SD_deg", "yaw_SD_deg", 4),
            ("roll_SD_deg", "roll_SD_deg", 4),
        ]:
            assert (
                abs(
                    j[("Comparator" if arm == "comparator" else "ST_DFSO") + "_" + col]
                    - j[name]
                ).max()
                < 0.501 * 10**-dec
            ), col
    print("S1 S2 S3 OK")
    keys = ["case_id", "path_id"]
    assert (
        len(v.groupby(keys)) == 4825
        and (v.groupby(keys).cumcount() + 1 == v.waypoint_index).all()
    )
    a = t[t.observation_status == "verified"].merge(
        v.groupby(keys).size().rename("n"), on=keys
    )
    assert len(a) == 28846 and (a.n == a.waypoints).all()
    geo = {
        k: g[["grid_i", "grid_j", "latitude_deg", "longitude_deg"]].to_numpy()
        for k, g in v.groupby(keys)
    }
    inp = t[t.arm == "Input"].set_index("case_id")
    geod = Geod(ellps="WGS84")

    @lru_cache(None)
    def geom(c, key):
        """Use exact directed grid overlap and midpoint distances in local WGS84 coordinates."""
        p, q = geo[c, inp.loc[c, "path_id"]], geo[c, key]
        if np.array_equal(p, q):
            return 100.0, 0.0

        def lens(x):
            return geod.inv(x[:-1, 3], x[:-1, 2], x[1:, 3], x[1:, 2])[2] / 1852

        L = lens(p)
        M = lens(q)
        tot = 0
        for A, B, l in zip(p, p[1:], L):
            x, y = A[:2]
            dx, dy = B[:2] - A[:2]
            r = q[:, :2] - [x, y]
            good = r[:, 0] * dy == r[:, 1] * dx
            f = r @ [dx, dy] / (dx * dx + dy * dy)
            end = 0
            for start, stop in sorted(
                zip(f[:-1][good[:-1] & good[1:]], f[1:][good[:-1] & good[1:]])
            ):
                if min(stop, 1) > max(start, end):
                    tot += l * (min(stop, 1) - max(start, end))
                    end = min(stop, 1)
        # At most half a nautical mile per interval. Weight by interval length.
        n = np.ceil(M * 2).astype(int)
        pts = np.vstack(
            [
                x + (y - x) * (np.arange(k)[:, None] + 0.5) / k
                for x, y, k in zip(q[:-1, 2:], q[1:, 2:], n)
            ]
        )
        phi = np.deg2rad(pts[:, 0])
        h = 1 - 0.0066943799901413165 * np.sin(phi) ** 2
        scale = (
            np.c_[
                110574.27582159436 / h**1.5,
                111319.49079327357 * np.cos(phi) / np.sqrt(h),
            ]
            / 1852
        )
        best = np.full(len(phi), np.inf)
        for x, y in zip(p[:-1, 2:], p[1:, 2:]):
            b = (pts - x) * scale
            d = (y - x) * scale
            f = np.clip((b * d).sum(1) / (d * d).sum(1), 0, 1)
            best = np.minimum(best, np.linalg.norm(b - f[:, None] * d, axis=1))
        return 100 * tot / L.sum(), np.average(best, weights=np.repeat(M / n, n))

    A = ["ST-DFSO", "window ILS"]
    B = [60, 120]
    K = ["case_id", "seed"]
    T10 = []
    T11 = []
    T12 = []
    ops = {}
    stats = {}
    gg = []
    # Measured / calculated ratios from Table S4, ordered roll, yaw, sway, surge.
    corners = list(
        itertools.product(
            [0.606 / 0.6365, 0.568 / 0.5269],
            [0.0897 / 0.1432, 0.136 / 0.1193],
            [0.595 / 0.46127, 0.213 / 0.12905],
            [0.394 / 0.351, 0.211 / 0.04182],
        )
    )
    y = 0.0897 / 0.1432
    r = 8.82 / 4.10
    sc = {
        "Reference": [1] * 4,
        "Beam yaw": [1, y, 1, 1],
        "No yaw": [1, 0, 1, 1],
        "Bichromatic roll": [r, 1, 1, 1],
        "Irregular 0°": [0.454 / 0.4449, 1, 0.064 / 0.00253, 0.175 / 0.09561],
        "Irregular 180°": [0.568 / 0.5269, 1, 0.062 / 0.00289, 0.394 / 0.351],
        "Beam + roll": [r, y, 1, 1],
        "Beam + roll + 90°": [r, y, 0.595 / 0.46127, 0.211 / 0.04182],
        "No yaw + roll": [r, 0, 1, 1],
    }
    T5 = []
    for b in B:
        X = []
        for arm in A:
            z = (
                t[(t.goal == "MMC") & (t.cpu_s == b) & (t.arm == arm)]
                .sort_values(K)
                .reset_index(drop=True)
            )
            assert len(z) == 360
            i = inp.loc[z.case_id].reset_index()
            g = 100 * (1 - z.MMC / i.MMC)
            h = np.array([geom(c, k) for c, k in zip(z.case_id, z.path_id)])
            for row, (keep, off) in zip(z.itertuples(), h):
                gg.append([row.case_id, row.seed, b, arm, keep, off])
            for label, mask in [
                ("All", g.notna()),
                ("Changed", z.path_id != i.path_id),
            ]:
                T10.append(
                    [
                        b,
                        arm,
                        label,
                        mask.sum(),
                        *[f"{x:.2f}" for x in [*h[mask].mean(0), g[mask].mean()]],
                    ]
                )
            for cap in [0, 15, 30, 60, 1e6]:
                ok = (i.MMC - z.MMC > 1e-10) & (
                    (z.time_h - i.time_h) * 60 <= cap + 1e-10
                )
                ops[b, arm, cap] = (ok, g.where(ok, 0), g[ok].mean())
            x = (
                z[["roll_SD_deg", "yaw_SD_deg", "sway_SD_ms", "surge_SD_ms"]].values
                * np.array([6 / 4, 5 / 1.59796433, 4 / 0.44687470, 4 / 0.18597043])
                / 19
            )
            assert abs(x.sum(1) - z.MMC).max() < 1e-8
            X.append(x)

        def sign(x):
            return np.where(abs(x) <= 1e-10, 0, np.sign(x))

        D = X[1] - X[0]
        for name, m in [*sc.items(), *enumerate(corners)]:
            diff = D @ m
            gain = 100 * diff / (X[1] @ m)
            stats[name, b] = [
                gain.mean(),
                sum(sign(diff) == sign(D.sum(1))),
                sum(gain.reshape(72, 5).mean(1) > 1e-8),
            ]
        for cap in [0, 15, 30, 60, 1e6]:
            (x, g, _), (y1, h, _) = [ops[b, a, cap] for a in A]
            d = (g - h).values.reshape(72, 5).mean(1)
            out = [
                str(x.sum()),
                str(y1.sum()),
                f"{g.mean():.2f}",
                f"{h.mean():.2f}",
                "/".join(str(m.sum()) for m in [d > 1e-8, abs(d) <= 1e-8, d < -1e-8]),
            ]
            T5.append([b, cap if cap < 1e6 else "Unlimited", *out])
    for name in sc:
        T11.append(
            [name]
            + [
                str(a)
                for b in B
                for a in [f"{stats[name,b][0]:.2f}", *stats[name, b][1:]]
            ]
        )
    row = ["16 combinations"]
    for b in B:
        for j, col in enumerate(zip(*(stats[i, b] for i in range(16)))):
            row.append(
                f"{min(col):.2f}–{max(col):.2f}" if not j else f"{min(col)}–{max(col)}"
            )
    T11.append(row)
    for a in A:
        for cap in [0, 15, 30, 60]:
            (x, _, m), (y, _, n) = [ops[b, a, cap] for b in B]
            T12.append(
                [
                    a,
                    cap,
                    *[v.sum() for v in (x & y, x & ~y, ~x & y, ~x & ~y)],
                    f"{m:.2f}",
                    f"{n:.2f}",
                ]
            )

    def save(name, rows, cols):
        pd.DataFrame(rows, columns=cols.split()).to_csv(
            output / (name + ".csv"), index=False
        )

    save(
        "table_5",
        T5,
        "cpu_s allowance_min qualifying_st qualifying_ils gain_st_pct gain_ils_pct wins_ties_losses",
    )
    save("table_s10", T10, "cpu_s method subset runs retained_pct offset_nm gain_pct")
    save(
        "table_s11",
        T11,
        "scenario gain60_pct same60 positive60 gain120_pct same120 positive120",
    )
    save(
        "table_s12",
        T12,
        "method allowance_min both only60 only120 neither conditional60_pct conditional120_pct",
    )
    save("geometry", gg, "case_id seed cpu_s method retained_pct offset_nm")
    save(
        "response_scenarios",
        [
            [b, k, *m, *stats[k, b]]
            for b in B
            for k, m in [*sc.items(), *enumerate(corners)]
        ],
        "cpu_s scenario roll yaw sway surge gain_pct same positive",
    )
    print("Tables 5, S10, S11 and S12 written to", output)


if __name__ == "__main__":
    main()
