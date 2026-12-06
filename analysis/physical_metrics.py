"""Convert a full native route audit to physical units and check the reconstruction."""
import hashlib
import json
import math
import sqlite3
from contextlib import closing
from functools import lru_cache
from pathlib import Path

GOALS = dict(VT="TIME", EC="FUEL", MMC="SAFETY_DENSITY", CEV="SAFETY_EXPOSURE", CC="COMPOSITE")
UNITS = ("time_h", "energy_GJ", "MMC", "CEV", "CC", "distance_nm", "roll_SD_deg", "yaw_SD_deg",
         "sway_SD_ms", "surge_SD_ms", "aft_yaw_MMC", "aft_distance_fraction", "wave_height_m",
         "weighted_cc_time", "weighted_cc_energy", "weighted_cc_motion")
CAPS = (10, 30, 60, 120)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read(path):
    return json.loads(Path(path).read_bytes())


def sha(data):
    return hashlib.sha256(data).hexdigest()


def close(a, b, label):
    require(math.isfinite(a) and math.isfinite(b) and math.isclose(a, b, rel_tol=2e-9, abs_tol=2e-12),
            f"{label}: {a} vs {b}")


def key(points):
    return "".join(f"{p['i']},{p['j']};" for p in points)


def rid(points):
    return sha(key(points).encode())


def score(metrics, goal):
    if goal == "VT":
        return metrics["time_h"]
    if goal == "EC":
        return metrics["energy_GJ"] * 1e9
    return metrics[goal]


@lru_cache(maxsize=12)
def grid(path, expected_sha):
    contents = Path(path).read_bytes()
    require(sha(contents) == expected_sha, f"grid changed: {path}")
    data = json.loads(contents)
    return data["area"], data["obstacleMap"]


@lru_cache(maxsize=16384)
def supercover(i, j, a, b):
    """Closed cells intersected by a segment between two grid centres, including exact corners."""
    di, dj = abs(a-i), abs(b-j)
    si, sj = (a > i)-(a < i), (b > j)-(b < j)
    vi = vj = 0
    cells = [(i, j)]
    while vi < di or vj < dj:
        dec = (1 + 2*vi)*dj - (1 + 2*vj)*di
        if dec <= 0 and vi < di:
            if dec == 0:
                cells.extend(((i+si, j), (i, j+sj)))
                j += sj
                vj += 1
            i += si
            vi += 1
        else:
            j += sj
            vj += 1
        cells.append((i, j))
    return tuple(cells)


def inverse_wgs84(lon1, lat1, lon2, lat2):
    """Vincenty's inverse solution for the short grid-to-grid legs, with endpoint back azimuth."""
    major = 6378137.0
    flattening = 1.0 / 298.257223563
    minor = major * (1.0-flattening)
    u1,u2 = [math.atan((1-flattening)*math.tan(math.radians(v))) for v in (lat1,lat2)]
    s1,c1,s2,c2 = math.sin(u1),math.cos(u1),math.sin(u2),math.cos(u2)
    longitude = math.radians((lon2-lon1+180)%360-180)
    lam = longitude
    for _ in range(100):
        sin_l,cos_l = math.sin(lam),math.cos(lam)
        first,second = c2*sin_l,c1*s2-s1*c2*cos_l
        sin_sigma=math.hypot(first,second)
        if sin_sigma==0:
            return 0.,180.,0.
        cos_sigma=s1*s2+c1*c2*cos_l
        sigma=math.atan2(sin_sigma,cos_sigma)
        sin_alpha=c1*c2*sin_l/sin_sigma
        cos_sq=max(0.,1-sin_alpha*sin_alpha)
        middle=cos_sigma-2*s1*s2/cos_sq if cos_sq>1e-15 else 0.
        coeff=flattening/16*cos_sq*(4+flattening*(4-3*cos_sq))
        nxt=longitude+(1-coeff)*flattening*sin_alpha*(sigma+coeff*sin_sigma*(middle+coeff*cos_sigma*(-1+2*middle**2)))
        if abs(nxt-lam)<1e-15:
            break
        lam=nxt
    else:
        raise ValueError("WGS84 inverse did not converge on a grid leg")
    u_sq=cos_sq*(major*major-minor*minor)/(minor*minor)
    a=1+u_sq/16384*(4096+u_sq*(-768+u_sq*(320-175*u_sq)))
    b=u_sq/1024*(256+u_sq*(-128+u_sq*(74-47*u_sq)))
    ds=b*sin_sigma*(middle+b/4*(cos_sigma*(-1+2*middle**2)-b/6*middle*(-3+4*sin_sigma**2)*(-3+4*middle**2)))
    start=math.degrees(math.atan2(c2*sin_l,c1*s2-s1*c2*cos_l))
    back=(math.degrees(math.atan2(c1*sin_l,-s1*c2+c1*s2*cos_l))+180)%360
    return start,back,minor*a*(sigma-ds)



def geometry(points, mask_path, mask_sha):
    area, mask = grid(str(mask_path), mask_sha)
    ny, nx = len(mask), len(mask[0])
    loc = [(p["i"], p["j"]) for p in points]
    require(len(loc) >= 2 and all(0 <= i < ny and 0 <= j < nx for i, j in loc), "invalid grid coordinates")
    cells = set()
    for (i, j), (a, b) in zip(loc, loc[1:]):
        cells.update(supercover(i,j,a,b))
    hit = sum(bool(mask[i][j]) for i,j in cells)
    repeats = len(loc)-len(set(loc))
    lat = [area["latMin"] + i*(area["latMax"]-area["latMin"])/(ny-1) for i,j in loc]
    lon = [area["lonMin"] + j*(area["lonMax"]-area["lonMin"])/(nx-1) for i,j in loc]
    forward,reverse,metres=zip(*(inverse_wgs84(a,b,c,d) for a,b,c,d in zip(lon,lat,lon[1:],lat[1:])))
    turns = [abs((heading-prev_reverse) % 360 - 180) for heading,prev_reverse in zip(forward[1:], reverse[:-1])]
    return dict(waypoints=len(loc), repeated_waypoints=repeats, forbidden_cells_touched=hit,
                backtracks=sum(a==c for a,c in zip(loc,loc[2:])), wgs84_length_nm=sum(metres)/1852,
                max_turn_deg=max(turns, default=0), turns_over_90=sum(v>90 for v in turns),
                turns_over_120=sum(v>120 for v in turns), turns_over_150=sum(v>150 for v in turns))


def route_metrics(audit, database):
    require(all(audit[k] for k in ("complete","practical","kinematics_complete","native_five_goal_match"))
            and not audit["contains_approximation"], "incomplete or approximate route evaluation")
    length = audit["distance_nm"]
    require(length > 0, "zero route length")
    quantities = dict(time_h=audit["time_hours"], energy_GJ=audit["fuel_j"]/1e9,
                      MMC=audit["risk_density"], CEV=audit["risk_total"], CC=audit["composite"],
                      distance_nm=length)
    for goal, native in GOALS.items():
        close(score(quantities, goal), audit["native_five_goal_costs"][native], native)
    close(quantities["MMC"]*length, quantities["CEV"], "MMC times length")
    weights = audit["objective_weights"]
    for suffix, weight, amount in (("time","time","normalized_time_integral"),
                                   ("energy","fuel","normalized_fuel_integral"),("motion","safety","risk_total")):
        quantities["weighted_cc_"+suffix] = weights[weight]*audit[amount]
    close(sum(quantities["weighted_cc_"+s] for s in ("time","energy","motion")), quantities["CC"], "CC decomposition")
    channel = audit["channel_exposure_partial"]
    w = audit["normalization"]["weights"]
    scales = audit["normalization"]["scales"]
    close(sum(channel), quantities["CEV"], "summed channel exposures")
    weighted_sd = [0.0]*4
    distance = aft_length = aft_yaw = wave = 0.0
    database = Path(database).resolve()
    wal = database.with_name(database.name+"-wal")
    uri = database.as_uri() + ("?mode=ro" if wal.is_file() and wal.stat().st_size else "?mode=ro&immutable=1")
    with closing(sqlite3.connect(uri, uri=True)) as db:
        for digest, q in audit["response_queries"].items():
            require(digest == q["input_sha256"] and q["status"] == "OK", "invalid physical response trace")
            row = db.execute("SELECT payload FROM unified_responses WHERE input_sha256=?", (digest,)).fetchone()
            require(row is not None, f"missing physical input {digest}")
            result = json.loads(row[0])
            require(result["input_sha256"] == digest, "physical input alias")
            physics = result["physics_input"]
            mu = physics["mu_deg"]
            nm = q["sampled_nm"]
            require(0 <= mu <= 180 and nm > 0 and len(q["sd"]) == 4, "invalid physical sample")
            distance += nm
            wave += nm*physics["Hm0_m"]
            for j in range(4):
                weighted_sd[j] += nm*q["sd"][j]
            if mu > 150:
                aft_length += nm
                aft_yaw += nm*q["sd"][1]*w[1]/scales[1]
    close(distance, length, "response-sampled route distance")
    for j, field in enumerate(("roll_SD_deg","yaw_SD_deg","sway_SD_ms","surge_SD_ms")):
        close(weighted_sd[j]*w[j]/scales[j], channel[j], "reconstructed "+field)
        quantities[field] = weighted_sd[j]/length
    quantities.update(aft_yaw_MMC=aft_yaw/length, aft_distance_fraction=aft_length/length,
                      wave_height_m=wave/length)
    require(all(math.isfinite(quantities[k]) for k in UNITS), "non-finite route metric")
    return quantities

