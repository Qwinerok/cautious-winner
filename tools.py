import math


TOLERANCE = 1e-9


def _xy(point):
    """
    Возвращает координаты X и Y.

    Поддерживает:
    - QPoint / QPointF;
    - tuple;
    - list.
    """
    if hasattr(point, "x") and callable(point.x):
        x = point.x()
    else:
        x = point[0]

    if hasattr(point, "y") and callable(point.y):
        y = point.y()
    else:
        y = point[1]

    return float(x), float(y)


def segment_distance(point, start, end):
    """
    Расстояние от точки до конечного отрезка.
    """
    px, py = _xy(point)
    ax, ay = _xy(start)
    bx, by = _xy(end)

    dx = bx - ax
    dy = by - ay

    length_squared = dx * dx + dy * dy

    if length_squared <= TOLERANCE:
        return math.hypot(
            px - ax,
            py - ay,
        )

    parameter = (
        (px - ax) * dx
        + (py - ay) * dy
    ) / length_squared

    parameter = max(
        0.0,
        min(
            1.0,
            parameter,
        ),
    )

    closest_x = ax + parameter * dx
    closest_y = ay + parameter * dy

    return math.hypot(
        px - closest_x,
        py - closest_y,
    )


def edge_length(points, index):
    """
    Длина ребра двумерного замкнутого контура.
    """
    if not points:
        return 0.0

    count = len(points)

    if count < 2:
        return 0.0

    start = points[index % count]
    end = points[(index + 1) % count]

    ax, ay = _xy(start)
    bx, by = _xy(end)

    return math.hypot(
        bx - ax,
        by - ay,
    )


def cutout_points(cutout, n=8):
    """
    Создаёт точки двумерного контура выреза.

    cutout должен содержать:
    {
        "origin": (x, y),
        "u": (ux, uy),
        "v": (vx, vy),
        "width": число,
        "depth": число,
        "radius": число
    }

    Векторы u и v нормализуются, поэтому width и depth
    всегда интерпретируются как реальные размеры.
    """
    try:
        origin = cutout["origin"]
        source_u = cutout["u"]
        source_v = cutout["v"]

        width = float(cutout["width"])
        depth = float(cutout["depth"])
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError(
            "Некорректные данные выреза."
        ) from error

    if width <= 0.0 or depth <= 0.0:
        raise ValueError(
            "Ширина и глубина выреза должны быть больше нуля."
        )

    length_u = math.hypot(
        float(source_u[0]),
        float(source_u[1]),
    )

    length_v = math.hypot(
        float(source_v[0]),
        float(source_v[1]),
    )

    if length_u <= TOLERANCE or length_v <= TOLERANCE:
        raise ValueError(
            "Оси выреза не должны иметь нулевую длину."
        )

    u = (
        float(source_u[0]) / length_u,
        float(source_u[1]) / length_u,
    )

    v = (
        float(source_v[0]) / length_v,
        float(source_v[1]) / length_v,
    )

    radius = max(
        0.0,
        min(
            float(cutout.get("radius", 0.0)),
            width / 2.0,
            depth / 2.0,
        ),
    )

    def point(local_x, local_y):
        return (
            float(origin[0])
            + u[0] * local_x
            + v[0] * local_y,
            float(origin[1])
            + u[1] * local_x
            + v[1] * local_y,
        )

    if radius <= TOLERANCE:
        return [
            point(0.0, 0.0),
            point(width, 0.0),
            point(width, depth),
            point(0.0, depth),
        ]

    steps = max(
        1,
        int(n),
    )

    result = []

    corners = [
        (
            radius,
            radius,
            180.0,
            270.0,
        ),
        (
            width - radius,
            radius,
            270.0,
            360.0,
        ),
        (
            width - radius,
            depth - radius,
            0.0,
            90.0,
        ),
        (
            radius,
            depth - radius,
            90.0,
            180.0,
        ),
    ]

    for (
        center_x,
        center_y,
        start_angle,
        end_angle,
    ) in corners:
        for step in range(steps + 1):
            ratio = step / steps

            angle = math.radians(
                start_angle
                + (
                    end_angle
                    - start_angle
                )
                * ratio
            )

            result.append(
                point(
                    center_x
                    + radius
                    * math.cos(angle),
                    center_y
                    + radius
                    * math.sin(angle),
                )
            )

    if len(result) > 1:
        distance = math.hypot(
            result[-1][0] - result[0][0],
            result[-1][1] - result[0][1],
        )

        if distance <= 1e-7:
            result.pop()

    return result