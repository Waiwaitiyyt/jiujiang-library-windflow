"""Coordinate and wind-direction conventions (task book sections 3.1 and 4.1).

Local frame: origin inside the library at screenshot pixel (911, 627);
+x along the road towards the upper right of the screenshot, +y normal to the
road towards the sports field, +z up. Right-handed. The true azimuth beta of +x
is NOT calibrated yet (None), so only relative directions delta = theta - beta
may be used for case naming.
"""
from math import radians, degrees, cos, sin, atan2, isclose

PX_ORIGIN = (911.0, 627.0)
PX_PER_M = 2.08          # 100 m scale bar ~ 208 px  ->  ~0.481 m/px
IMAGE_SIZE_PX = (1914, 952)


def px_to_local(u, v):
    """Screenshot pixel (u right, v down) -> local metres. Valid only for the
    original, uncropped 1914 x 952 screenshot."""
    du, dv = u - PX_ORIGIN[0], v - PX_ORIGIN[1]
    return ((0.96 * du - 0.28 * dv) / PX_PER_M,
            (-0.28 * du - 0.96 * dv) / PX_PER_M)


def local_to_px(x, y):
    """Inverse of px_to_local. The matrix [[.96,-.28],[-.28,-.96]] is
    orthonormal and symmetric, hence its own inverse."""
    return (PX_ORIGIN[0] + PX_PER_M * (0.96 * x - 0.28 * y),
            PX_ORIGIN[1] + PX_PER_M * (-0.28 * x - 0.96 * y))


def wind_to_local(theta_deg, beta_deg):
    """Unit velocity vector, in the local frame, of a horizontal wind blowing
    FROM meteorological direction theta (clockwise from true north), when the
    local +x axis has true azimuth beta. Verbatim from the task book."""
    a = radians(theta_deg - beta_deg)
    return -cos(a), sin(a), 0.0


def relative_to_local(delta_deg):
    """Same as wind_to_local with beta = 0 reference: delta = theta - beta.
    delta = 0 blows from +x towards -x (right to left along the street)."""
    return wind_to_local(delta_deg, 0.0)


def wrap_deg(a):
    """Wrap an angle to (-180, 180]."""
    a = (a + 180.0) % 360.0 - 180.0
    return 180.0 if isclose(a, -180.0, abs_tol=1e-12) else a


def relative_case_tag(delta_deg):
    """REL_m045 / REL_p000 / REL_p180. 180 deg is kept as p180."""
    d = wrap_deg(delta_deg)
    r = int(round(d))
    if not isclose(d, r, abs_tol=1e-9):
        raise ValueError("relative angles must be whole degrees for case tags: %r" % delta_deg)
    return "REL_%s%03d" % ("m" if r < 0 else "p", abs(r))


def true_case_tag(theta_deg):
    """Only allowed once beta has been calibrated."""
    return "TRUE_%03d" % (int(round(theta_deg)) % 360)


def flow_heading_local_deg(vec):
    """Heading (counter-clockwise from +x) of the direction the air moves TO."""
    return degrees(atan2(vec[1], vec[0]))


def to_wind_frame(x, y, flow_vec):
    """Local (x, y) -> (s streamwise, n crosswind, n = left of the flow)."""
    dx, dy = flow_vec[0], flow_vec[1]
    return x * dx + y * dy, -x * dy + y * dx


def from_wind_frame(s, n, flow_vec):
    dx, dy = flow_vec[0], flow_vec[1]
    return s * dx - n * dy, s * dy + n * dx
