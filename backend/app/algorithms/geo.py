"""Geographic distance helpers.

Pure functions over coordinates - no framework, no database, no I/O.
"""

from math import asin, cos, radians, sin, sqrt

EARTH_RADIUS_KM = 6371.0088
"""Mean Earth radius (IUGG), in kilometres."""


def haversine_distance_km(
    latitude_a: float, longitude_a: float, latitude_b: float, longitude_b: float
) -> float:
    """Great-circle distance between two coordinates, in kilometres.

    This is the straight-line distance *through the air*. It is always less than
    or equal to the real road distance, which is exactly what makes it a valid
    A* heuristic later - a heuristic that ever over-estimates would let A*
    return a route that is not the shortest.

    It is deliberately **not** a substitute for an edge weight: a road network
    edge carries the surveyed road distance, which this cannot know.
    """
    lat_a, lon_a, lat_b, lon_b = map(radians, (latitude_a, longitude_a, latitude_b, longitude_b))

    delta_lat = lat_b - lat_a
    delta_lon = lon_b - lon_a

    inner = sin(delta_lat / 2) ** 2 + cos(lat_a) * cos(lat_b) * sin(delta_lon / 2) ** 2
    return 2 * EARTH_RADIUS_KM * asin(sqrt(inner))
