import math

from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepBuilderAPI import (
    BRepBuilderAPI_MakeEdge,
    BRepBuilderAPI_MakeFace,
    BRepBuilderAPI_MakePolygon,
    BRepBuilderAPI_MakeWire,
)
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepFilletAPI import (
    BRepFilletAPI_MakeChamfer,
    BRepFilletAPI_MakeFillet,
)
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
from OCP.GC import GC_MakeArcOfCircle
from OCP.TopAbs import (
    TopAbs_EDGE,
    TopAbs_FACE,
    TopAbs_REVERSED,
)
from OCP.TopExp import TopExp_Explorer
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import (
    TopoDS,
    TopoDS_Edge,
    TopoDS_Face,
)
from OCP.gp import (
    gp_Pnt,
    gp_Vec,
)


TOLERANCE = 1e-7


# ======================================================================
# ПРЕОБРАЗОВАНИЕ ТИПОВ OCP
# ======================================================================

def to_topods_edge(shape):
    """
    Преобразует TopoDS_Shape в TopoDS_Edge.

    Поддерживает несколько вариантов API OCP.
    """
    if shape is None:
        raise TypeError("Нельзя преобразовать None в TopoDS_Edge.")

    for method_name in (
        "Edge_s",
        "Edge_",
        "Edge",
    ):
        method = getattr(TopoDS, method_name, None)

        if callable(method):
            try:
                return method(shape)
            except (TypeError, RuntimeError):
                pass

    try:
        return TopoDS_Edge(shape)
    except (TypeError, RuntimeError) as error:
        raise TypeError(
            "Не удалось преобразовать TopoDS_Shape "
            "в TopoDS_Edge."
        ) from error


def to_topods_face(shape):
    """
    Преобразует TopoDS_Shape в TopoDS_Face.

    Поддерживает несколько вариантов API OCP.
    """
    if shape is None:
        raise TypeError("Нельзя преобразовать None в TopoDS_Face.")

    for method_name in (
        "Face_s",
        "Face_",
        "Face",
    ):
        method = getattr(TopoDS, method_name, None)

        if callable(method):
            try:
                return method(shape)
            except (TypeError, RuntimeError):
                pass

    try:
        return TopoDS_Face(shape)
    except (TypeError, RuntimeError) as error:
        raise TypeError(
            "Не удалось преобразовать TopoDS_Shape "
            "в TopoDS_Face."
        ) from error


# ======================================================================
# МАТЕМАТИЧЕСКИЕ ФУНКЦИИ
# ======================================================================

def distance_3d(first, second):
    """
    Расстояние между двумя 3D-точками.
    """
    return math.sqrt(
        (
            float(first[0]) - float(second[0])
        ) ** 2
        + (
            float(first[1]) - float(second[1])
        ) ** 2
        + (
            float(first[2]) - float(second[2])
        ) ** 2
    )


def point_tuple(point):
    """
    Преобразует gp_Pnt в обычный кортеж.
    """
    return (
        float(point.X()),
        float(point.Y()),
        float(point.Z()),
    )


def points_equal(first, second, tolerance=TOLERANCE):
    """
    Проверяет совпадение двух 3D-точек.
    """
    return distance_3d(first, second) <= tolerance


def normalize_2d(vector, description):
    """
    Нормализует двумерный вектор.
    """
    x = float(vector[0])
    y = float(vector[1])

    length = math.hypot(x, y)

    if length <= TOLERANCE:
        raise ValueError(
            f"Невозможно нормализовать вектор: {description}."
        )

    return (
        x / length,
        y / length,
    )


# ======================================================================
# СОЗДАНИЕ РЁБЕР И КОНТУРОВ
# ======================================================================

def make_line(start, end):
    """
    Создаёт прямолинейное топологическое ребро.
    """
    if points_equal(start, end):
        return None

    builder = BRepBuilderAPI_MakeEdge(
        gp_Pnt(
            float(start[0]),
            float(start[1]),
            float(start[2]),
        ),
        gp_Pnt(
            float(end[0]),
            float(end[1]),
            float(end[2]),
        ),
    )

    if not builder.IsDone():
        raise ValueError("Не удалось построить отрезок.")

    return builder.Edge()


def make_arc(start, middle, end):
    """
    Создаёт дугу окружности по трём точкам.
    """
    if points_equal(start, middle):
        raise ValueError(
            "Начальная и средняя точки дуги совпадают."
        )

    if points_equal(middle, end):
        raise ValueError(
            "Средняя и конечная точки дуги совпадают."
        )

    if points_equal(start, end):
        raise ValueError(
            "Начальная и конечная точки дуги совпадают."
        )

    arc_builder = GC_MakeArcOfCircle(
        gp_Pnt(
            float(start[0]),
            float(start[1]),
            float(start[2]),
        ),
        gp_Pnt(
            float(middle[0]),
            float(middle[1]),
            float(middle[2]),
        ),
        gp_Pnt(
            float(end[0]),
            float(end[1]),
            float(end[2]),
        ),
    )

    if not arc_builder.IsDone():
        raise ValueError("Не удалось построить дугу.")

    edge_builder = BRepBuilderAPI_MakeEdge(
        arc_builder.Value()
    )

    if not edge_builder.IsDone():
        raise ValueError(
            "Не удалось создать топологическое ребро дуги."
        )

    return edge_builder.Edge()


def make_wire(edges):
    """
    Создаёт TopoDS_Wire из последовательности рёбер.
    """
    builder = BRepBuilderAPI_MakeWire()
    added_count = 0

    for edge in edges:
        if edge is None:
            continue

        builder.Add(edge)
        added_count += 1

    if added_count < 1:
        raise ValueError(
            "Нельзя построить контур без рёбер."
        )

    if not builder.IsDone():
        raise ValueError(
            "Не удалось построить связный замкнутый контур."
        )

    return builder.Wire()


def clean_polygon_points(points):
    """
    Удаляет последовательные совпадающие точки и повтор
    первой точки в конце контура.
    """
    if not isinstance(points, (list, tuple)):
        raise ValueError(
            "Контур столешницы должен быть списком точек."
        )

    clean = []

    for source_point in points:
        if (
            not isinstance(source_point, (list, tuple))
            or len(source_point) < 2
        ):
            raise ValueError(
                "Каждая точка контура должна содержать X и Y."
            )

        current = (
            float(source_point[0]),
            float(source_point[1]),
        )

        if not clean:
            clean.append(current)
            continue

        distance = math.hypot(
            current[0] - clean[-1][0],
            current[1] - clean[-1][1],
        )

        if distance > TOLERANCE:
            clean.append(current)

    if len(clean) > 1:
        closing_distance = math.hypot(
            clean[0][0] - clean[-1][0],
            clean[0][1] - clean[-1][1],
        )

        if closing_distance <= TOLERANCE:
            clean.pop()

    if len(clean) < 3:
        raise ValueError(
            "Контур должен содержать не менее трёх "
            "различных точек."
        )

    return clean


def polygon_wire(points, z=0.0):
    """
    Создаёт замкнутый полигональный контур столешницы.
    """
    clean = clean_polygon_points(points)

    builder = BRepBuilderAPI_MakePolygon()

    for x, y in clean:
        builder.Add(
            gp_Pnt(
                float(x),
                float(y),
                float(z),
            )
        )

    builder.Close()

    if not builder.IsDone():
        raise ValueError(
            "Не удалось построить внешний контур столешницы."
        )

    return builder.Wire()


def rounded_cutout_wire(cutout, z=0.0):
    """
    Создаёт точный контур прямоугольного выреза
    со скруглёнными углами.

    Радиусные углы являются настоящими дугами окружности,
    а не набором коротких прямых отрезков.
    """
    if not isinstance(cutout, dict):
        raise ValueError(
            "Описание выреза должно быть словарём."
        )

    try:
        origin = cutout["origin"]
        source_u = cutout["u"]
        source_v = cutout["v"]

        width = float(cutout["width"])
        depth = float(cutout["depth"])
    except (KeyError, TypeError, ValueError, IndexError) as error:
        raise ValueError(
            "Некорректные данные выреза."
        ) from error

    if width <= TOLERANCE:
        raise ValueError(
            "Ширина выреза должна быть больше нуля."
        )

    if depth <= TOLERANCE:
        raise ValueError(
            "Глубина выреза должна быть больше нуля."
        )

    u = normalize_2d(
        source_u,
        "ось U выреза",
    )

    v = normalize_2d(
        source_v,
        "ось V выреза",
    )

    dot_product = u[0] * v[0] + u[1] * v[1]

    if abs(dot_product) > 0.001:
        raise ValueError(
            "Оси U и V выреза должны быть перпендикулярными."
        )

    try:
        radius = float(
            cutout.get(
                "radius",
                0.0,
            )
        )
    except (TypeError, ValueError) as error:
        raise ValueError(
            "Некорректный радиус выреза."
        ) from error

    if not math.isfinite(radius):
        raise ValueError(
            "Некорректный радиус выреза."
        )

    radius = max(
        0.0,
        min(
            radius,
            width / 2.0,
            depth / 2.0,
        ),
    )

    origin_x = float(origin[0])
    origin_y = float(origin[1])
    z = float(z)

    def point(local_x, local_y):
        return (
            origin_x
            + u[0] * float(local_x)
            + v[0] * float(local_y),
            origin_y
            + u[1] * float(local_x)
            + v[1] * float(local_y),
            z,
        )

    if radius <= TOLERANCE:
        corners = [
            point(0.0, 0.0),
            point(width, 0.0),
            point(width, depth),
            point(0.0, depth),
        ]

        edges = []

        for index in range(4):
            edges.append(
                make_line(
                    corners[index],
                    corners[(index + 1) % 4],
                )
            )

        return make_wire(edges)

    diagonal = radius / math.sqrt(2.0)

    bottom_left = point(
        radius,
        0.0,
    )

    bottom_right = point(
        width - radius,
        0.0,
    )

    right_bottom = point(
        width,
        radius,
    )

    right_top = point(
        width,
        depth - radius,
    )

    top_right = point(
        width - radius,
        depth,
    )

    top_left = point(
        radius,
        depth,
    )

    left_top = point(
        0.0,
        depth - radius,
    )

    left_bottom = point(
        0.0,
        radius,
    )

    edges = [
        make_line(
            bottom_left,
            bottom_right,
        ),

        make_arc(
            bottom_right,
            point(
                width - radius + diagonal,
                radius - diagonal,
            ),
            right_bottom,
        ),

        make_line(
            right_bottom,
            right_top,
        ),

        make_arc(
            right_top,
            point(
                width - radius + diagonal,
                depth - radius + diagonal,
            ),
            top_right,
        ),

        make_line(
            top_right,
            top_left,
        ),

        make_arc(
            top_left,
            point(
                radius - diagonal,
                depth - radius + diagonal,
            ),
            left_top,
        ),

        make_line(
            left_top,
            left_bottom,
        ),

        make_arc(
            left_bottom,
            point(
                radius - diagonal,
                radius - diagonal,
            ),
            bottom_left,
        ),
    ]

    return make_wire(edges)


# ======================================================================
# СОЗДАНИЕ ТВЁРДОГО ТЕЛА
# ======================================================================

def make_prism(wire, top, bottom):
    """
    Создаёт полнотелую призму между уровнями top и bottom.

    Переданный wire должен находиться на уровне top.
    """
    top = float(top)
    bottom = float(bottom)

    height = bottom - top

    if abs(height) <= TOLERANCE:
        raise ValueError(
            "Толщина тела должна быть больше нуля."
        )

    face_builder = BRepBuilderAPI_MakeFace(wire)

    if not face_builder.IsDone():
        raise ValueError(
            "Не удалось построить плоскую поверхность контура."
        )

    prism_builder = BRepPrimAPI_MakePrism(
        face_builder.Face(),
        gp_Vec(
            0.0,
            0.0,
            height,
        ),
    )

    if not prism_builder.IsDone():
        raise ValueError(
            "Не удалось построить полнотелую фигуру."
        )

    return prism_builder.Shape()


def validate(shape, message):
    """
    Проверяет существование и топологическую корректность тела.
    """
    if shape is None:
        raise ValueError(message)

    try:
        if shape.IsNull():
            raise ValueError(message)
    except AttributeError as error:
        raise ValueError(message) from error

    analyzer = BRepCheck_Analyzer(shape)

    if not analyzer.IsValid():
        raise ValueError(message)

    return shape


def build_base_body(model):
    """
    Создаёт исходное тело столешницы и выполняет
    сквозные вырезы мойки и варочной панели.
    """
    if not isinstance(model, dict):
        raise ValueError(
            "Модель столешницы должна быть словарём."
        )

    try:
        thickness = float(model["thickness"])
        outline = model["outline"]
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError(
            "Некорректные параметры столешницы."
        ) from error

    if not math.isfinite(thickness):
        raise ValueError(
            "Некорректная толщина столешницы."
        )

    if thickness <= TOLERANCE:
        raise ValueError(
            "Толщина столешницы должна быть больше нуля."
        )

    top = 0.0
    bottom = -thickness

    outer_wire = polygon_wire(
        outline,
        z=top,
    )

    body = make_prism(
        outer_wire,
        top=top,
        bottom=bottom,
    )

    body = validate(
        body,
        "Не удалось создать исходное тело столешницы.",
    )

    cutouts = model.get(
        "cutouts",
        [],
    )

    if cutouts is None:
        cutouts = []

    if not isinstance(cutouts, (list, tuple)):
        raise ValueError(
            "Список вырезов имеет некорректный формат."
        )

    cutter_margin = max(
        0.05,
        thickness * 0.002,
    )

    for cutout_index, cutout in enumerate(cutouts):
        cutter_top = top + cutter_margin
        cutter_bottom = bottom - cutter_margin

        try:
            cutout_wire = rounded_cutout_wire(
                cutout,
                z=cutter_top,
            )

            cutter = make_prism(
                cutout_wire,
                top=cutter_top,
                bottom=cutter_bottom,
            )

            cutter = validate(
                cutter,
                "Не удалось построить тело выреза.",
            )

            cut_builder = BRepAlgoAPI_Cut(
                body,
                cutter,
            )

            cut_builder.Build()

            if not cut_builder.IsDone():
                raise ValueError(
                    "OpenCascade не смог выполнить вырез."
                )

            result = cut_builder.Shape()

            body = validate(
                result,
                "После выполнения выреза получилось "
                "некорректное тело.",
            )

        except Exception as error:
            raise ValueError(
                f"Не удалось выполнить вырез №"
                f"{cutout_index + 1}: {error}"
            ) from error

    return validate(
        body,
        "Исходное тело столешницы некорректно.",
    )


# ======================================================================
# ПОЛУЧЕНИЕ ВСЕХ РЁБЕР
# ======================================================================

def collect_edges(shape):
    """
    Возвращает все уникальные рёбра тела.

    Намеренно отсутствует фильтрация по высоте,
    направлению или положению ребра.

    Поэтому результат включает:

    - верхние наружные рёбра;
    - нижние наружные рёбра;
    - вертикальные наружные рёбра;
    - верхние рёбра вырезов;
    - нижние рёбра вырезов;
    - вертикальные рёбра вырезов;
    - прямые рёбра;
    - дуговые рёбра;
    - новые рёбра фасок и скруглений.
    """
    validate(
        shape,
        "Невозможно получить рёбра некорректного тела.",
    )

    result = []

    explorer = TopExp_Explorer(
        shape,
        TopAbs_EDGE,
    )

    while explorer.More():
        edge = to_topods_edge(
            explorer.Current()
        )

        duplicate = False

        for existing in result:
            try:
                if edge.IsSame(existing):
                    duplicate = True
                    break
            except (AttributeError, RuntimeError):
                pass

        if not duplicate:
            result.append(edge)

        explorer.Next()

    return result


def sample_edge(edge, count=33):
    """
    Равномерно семплирует топологическое ребро.

    Возвращает список 3D-точек.
    """
    count = max(
        2,
        int(count),
    )

    adaptor = BRepAdaptor_Curve(edge)

    first_parameter = float(
        adaptor.FirstParameter()
    )

    last_parameter = float(
        adaptor.LastParameter()
    )

    if (
        not math.isfinite(first_parameter)
        or not math.isfinite(last_parameter)
    ):
        raise ValueError(
            "Ребро имеет бесконечный диапазон параметров."
        )

    result = []

    for index in range(count):
        ratio = index / (count - 1)

        parameter = (
            first_parameter
            + (
                last_parameter
                - first_parameter
            )
            * ratio
        )

        point = adaptor.Value(parameter)

        result.append(
            point_tuple(point)
        )

    return result


def approximate_edge_length(edge, count=129):
    """
    Приближённо вычисляет длину ребра по плотной выборке.
    """
    points = sample_edge(
        edge,
        count=max(
            2,
            int(count),
        ),
    )

    result = 0.0

    for index in range(len(points) - 1):
        result += distance_3d(
            points[index],
            points[index + 1],
        )

    return result


def edge_signature(edge):
    """
    Создаёт сериализуемую сигнатуру ребра.

    Сигнатура не зависит от направления обхода ребра.
    Её можно сохранять в JSON проекта.
    """
    adaptor = BRepAdaptor_Curve(edge)

    sampled_points = sample_edge(
        edge,
        count=9,
    )

    points = [
        [
            round(float(coordinate), 6)
            for coordinate in point
        ]
        for point in sampled_points
    ]

    reversed_points = list(
        reversed(points)
    )

    if reversed_points < points:
        points = reversed_points

    length = approximate_edge_length(
        edge,
        count=129,
    )

    return {
        "curve_type": str(
            adaptor.GetType()
        ),
        "length": round(
            float(length),
            6,
        ),
        "points": points,
    }


def edge_catalog(shape, sample_count=33):
    """
    Возвращает каталог всех доступных рёбер тела.

    Формат элемента:

    {
        "id": 0,
        "edge": TopoDS_Edge,
        "signature": {...},
        "points": [(x, y, z), ...]
    }
    """
    result = []

    edges = collect_edges(shape)

    for index, edge in enumerate(edges):
        result.append(
            {
                "id": index,
                "edge": edge,
                "signature": edge_signature(edge),
                "points": sample_edge(
                    edge,
                    sample_count,
                ),
            }
        )

    return result


def get_edge_by_id(shape, edge_id):
    """
    Возвращает ребро по идентификатору текущего каталога.
    """
    try:
        edge_id = int(edge_id)
    except (TypeError, ValueError) as error:
        raise ValueError(
            "Некорректный идентификатор ребра."
        ) from error

    edges = collect_edges(shape)

    if edge_id < 0 or edge_id >= len(edges):
        raise ValueError(
            f"Ребро с идентификатором {edge_id} не найдено."
        )

    return edges[edge_id]


def get_edge_signature_by_id(shape, edge_id):
    """
    Возвращает сериализуемую сигнатуру выбранного ребра.
    """
    edge = get_edge_by_id(
        shape,
        edge_id,
    )

    return edge_signature(edge)


# ======================================================================
# ПОИСК РЕБРА ПОСЛЕ ПЕРЕСТРОЕНИЯ
# ======================================================================

def normalize_signature(value):
    """
    Извлекает сигнатуру из разных вариантов данных,
    которые может передать viewport.
    """
    if not isinstance(value, dict):
        return None

    if (
        "curve_type" in value
        and "length" in value
        and "points" in value
    ):
        return value

    nested = value.get("signature")

    if isinstance(nested, dict):
        return nested

    nested = value.get("edge_signature")

    if isinstance(nested, dict):
        return nested

    return None


def signature_distance(first, second):
    """
    Оценивает различие между двумя сигнатурами рёбер.

    Чем меньше результат, тем больше рёбра похожи.
    """
    first = normalize_signature(first)
    second = normalize_signature(second)

    if first is None or second is None:
        return float("inf")

    first_points = first.get(
        "points",
        [],
    )

    second_points = second.get(
        "points",
        [],
    )

    if len(first_points) != len(second_points):
        return float("inf")

    if len(first_points) < 2:
        return float("inf")

    first_curve_type = str(
        first.get(
            "curve_type",
            "",
        )
    )

    second_curve_type = str(
        second.get(
            "curve_type",
            "",
        )
    )

    if first_curve_type != second_curve_type:
        return float("inf")

    try:
        first_length = float(
            first.get(
                "length",
                0.0,
            )
        )

        second_length = float(
            second.get(
                "length",
                0.0,
            )
        )
    except (TypeError, ValueError):
        return float("inf")

    length_error = abs(
        first_length - second_length
    )

    points_error = 0.0

    try:
        for first_point, second_point in zip(
            first_points,
            second_points,
        ):
            points_error += distance_3d(
                first_point,
                second_point,
            )
    except (
        TypeError,
        ValueError,
        IndexError,
    ):
        return float("inf")

    return length_error + points_error


def find_edge_by_signature(
    shape,
    signature,
    catalog=None,
    used_edges=None,
):
    """
    Находит ребро после повторного построения тела.

    used_edges нужен при выборе нескольких рёбер,
    чтобы одно найденное ребро не использовалось дважды.
    """
    signature = normalize_signature(signature)

    if signature is None:
        return None

    if catalog is None:
        catalog = edge_catalog(
            shape,
            sample_count=33,
        )

    if used_edges is None:
        used_edges = []

    candidates = []

    for item in catalog:
        candidate_edge = item["edge"]

        already_used = False

        for used_edge in used_edges:
            try:
                if candidate_edge.IsSame(used_edge):
                    already_used = True
                    break
            except (AttributeError, RuntimeError):
                pass

        if already_used:
            continue

        error = signature_distance(
            signature,
            item["signature"],
        )

        if math.isfinite(error):
            candidates.append(
                (
                    error,
                    item,
                )
            )

    if not candidates:
        return None

    candidates.sort(
        key=lambda pair: pair[0]
    )

    best_error, best_item = candidates[0]

    try:
        expected_length = abs(
            float(
                signature.get(
                    "length",
                    1.0,
                )
            )
        )
    except (TypeError, ValueError):
        expected_length = 1.0

    expected_length = max(
        1.0,
        expected_length,
    )

    allowed_error = max(
        0.02,
        expected_length * 0.005,
    )

    if best_error > allowed_error:
        return None

    return best_item["edge"]


def extract_operation_edge_descriptions(operation):
    """
    Получает описания выбранных рёбер из операции.

    Поддерживаются варианты:

    operation["edges"]
    operation["edge"]
    operation["signature"]
    operation["edge_signature"]
    operation["edge_ids"]
    operation["edge_id"]
    """
    descriptions = []

    if "edges" in operation:
        value = operation["edges"]

        if isinstance(value, (list, tuple)):
            descriptions.extend(value)
        elif value is not None:
            descriptions.append(value)

    if not descriptions and "edge" in operation:
        value = operation["edge"]

        if value is not None:
            descriptions.append(value)

    if not descriptions and "signature" in operation:
        value = operation["signature"]

        if value is not None:
            descriptions.append(value)

    if not descriptions and "edge_signature" in operation:
        value = operation["edge_signature"]

        if value is not None:
            descriptions.append(value)

    if not descriptions and "edge_ids" in operation:
        value = operation["edge_ids"]

        if isinstance(value, (list, tuple)):
            descriptions.extend(value)
        elif value is not None:
            descriptions.append(value)

    if not descriptions and "edge_id" in operation:
        value = operation["edge_id"]

        if value is not None:
            descriptions.append(value)

    return descriptions


def resolve_operation_edges(shape, operation):
    """
    Восстанавливает все выбранные рёбра операции.

    Основной надёжный формат — сигнатуры рёбер.
    Числовые идентификаторы также поддерживаются,
    но только для текущей версии тела.
    """
    descriptions = extract_operation_edge_descriptions(
        operation
    )

    if not descriptions:
        return []

    catalog = edge_catalog(
        shape,
        sample_count=33,
    )

    result = []

    for description in descriptions:
        edge = None

        if isinstance(description, bool):
            edge = None

        elif isinstance(description, int):
            edge_id = description

            if 0 <= edge_id < len(catalog):
                edge = catalog[edge_id]["edge"]

        elif isinstance(description, float):
            if description.is_integer():
                edge_id = int(description)

                if 0 <= edge_id < len(catalog):
                    edge = catalog[edge_id]["edge"]

        elif isinstance(description, str):
            try:
                edge_id = int(description)

                if 0 <= edge_id < len(catalog):
                    edge = catalog[edge_id]["edge"]
            except ValueError:
                edge = None

        elif isinstance(description, dict):
            signature = normalize_signature(
                description
            )

            if signature is not None:
                edge = find_edge_by_signature(
                    shape,
                    signature,
                    catalog=catalog,
                    used_edges=result,
                )
            else:
                possible_id = description.get(
                    "id",
                    description.get(
                        "edge_id"
                    ),
                )

                if possible_id is not None:
                    try:
                        edge_id = int(possible_id)

                        if 0 <= edge_id < len(catalog):
                            edge = catalog[edge_id]["edge"]
                    except (TypeError, ValueError):
                        edge = None

        if edge is None:
            raise ValueError(
                "Не удалось найти сохранённое ребро после "
                "перестроения модели. Удалите эту операцию "
                "кромки и выберите ребро повторно."
            )

        duplicate = False

        for existing in result:
            try:
                if edge.IsSame(existing):
                    duplicate = True
                    break
            except (AttributeError, RuntimeError):
                pass

        if not duplicate:
            result.append(edge)

    return result


# ======================================================================
# СОЗДАНИЕ ОПЕРАЦИЙ ДЛЯ VIEWPORT
# ======================================================================

def create_edge_operation(
    shape,
    edge_ids,
    kind,
    value,
):
    """
    Создаёт готовое описание обработки выбранных рёбер.

    Пример:

        operation = create_edge_operation(
            shape,
            [3, 5],
            "fillet",
            6.0,
        )

    Результат можно добавить в model["operations"].
    """
    if isinstance(edge_ids, (int, float, str)):
        edge_ids = [edge_ids]

    if not isinstance(edge_ids, (list, tuple)):
        raise ValueError(
            "Список выбранных рёбер имеет неверный формат."
        )

    normalized_kind = str(kind).strip().lower()

    try:
        numeric_value = float(value)
    except (TypeError, ValueError) as error:
        raise ValueError(
            "Размер обработки должен быть числом."
        ) from error

    if (
        not math.isfinite(numeric_value)
        or numeric_value <= TOLERANCE
    ):
        raise ValueError(
            "Размер обработки должен быть больше нуля."
        )

    signatures = []

    for edge_id in edge_ids:
        signatures.append(
            get_edge_signature_by_id(
                shape,
                int(edge_id),
            )
        )

    if normalized_kind in {
        "fillet",
        "radius",
        "round",
        "rounding",
        "r",
        "r3",
        "r6",
        "r9",
        "r12",
    }:
        return {
            "kind": "fillet",
            "radius": numeric_value,
            "edges": signatures,
        }

    if normalized_kind in {
        "chamfer",
        "bevel",
        "z",
        "z-chamfer",
        "z_chamfer",
    }:
        return {
            "kind": "chamfer",
            "size": numeric_value,
            "angle": 45.0,
            "edges": signatures,
        }

    raise ValueError(
        f"Неизвестный тип обработки: {kind}"
    )


# ======================================================================
# ФАСКИ И СКРУГЛЕНИЯ OPENCASCADE
# ======================================================================

def read_positive_value(
    operation,
    names,
    description,
):
    """
    Получает положительный числовой размер операции.
    """
    raw_value = None

    for name in names:
        if name in operation:
            raw_value = operation[name]
            break

    if raw_value is None:
        raise ValueError(
            f"Не задан размер операции: {description}."
        )

    try:
        value = float(raw_value)
    except (TypeError, ValueError) as error:
        raise ValueError(
            f"Некорректный размер операции: {description}."
        ) from error

    if not math.isfinite(value):
        raise ValueError(
            f"Некорректный размер операции: {description}."
        )

    if value <= TOLERANCE:
        raise ValueError(
            f"Размер операции «{description}» "
            "должен быть больше нуля."
        )

    return value


def apply_fillet(shape, edges, radius):
    """
    Выполняет настоящее твердотельное скругление.

    Геометрия тела физически изменяется. Полезная площадь
    не сдвигается наружу и не создаётся декоративный козырёк.
    """
    if not edges:
        return shape

    radius = float(radius)

    builder = BRepFilletAPI_MakeFillet(
        shape
    )

    for edge in edges:
        try:
            builder.Add(
                radius,
                edge,
            )
        except (TypeError, RuntimeError) as error:
            raise ValueError(
                "Выбранное ребро нельзя добавить "
                "в операцию скругления."
            ) from error

    try:
        builder.Build()
    except RuntimeError as error:
        raise ValueError(
            "OpenCascade не смог построить скругление. "
            "Уменьшите радиус или выберите другое ребро."
        ) from error

    if not builder.IsDone():
        raise ValueError(
            "Скругление невозможно построить с выбранным "
            "радиусом. Радиус может быть слишком большим "
            "для толщины детали или длины соседних граней."
        )

    result = builder.Shape()

    return validate(
        result,
        "После скругления получилось некорректное тело.",
    )


def apply_chamfer(shape, edges, size):
    """
    Выполняет настоящую равностороннюю фаску 45 градусов.

    При одинаковых расстояниях на соседних поверхностях
    OpenCascade создаёт фаску с углом 45°.
    """
    if not edges:
        return shape

    size = float(size)

    builder = BRepFilletAPI_MakeChamfer(
        shape
    )

    for edge in edges:
        try:
            builder.Add(
                size,
                edge,
            )
        except (TypeError, RuntimeError) as error:
            raise ValueError(
                "Выбранное ребро нельзя добавить "
                "в операцию фаски."
            ) from error

    try:
        builder.Build()
    except RuntimeError as error:
        raise ValueError(
            "OpenCascade не смог построить фаску. "
            "Уменьшите размер или выберите другое ребро."
        ) from error

    if not builder.IsDone():
        raise ValueError(
            "Фаску невозможно построить с выбранным "
            "размером. Возможно, размер слишком большой "
            "или у ребра нет двух подходящих поверхностей."
        )

    result = builder.Shape()

    return validate(
        result,
        "После построения фаски получилось "
        "некорректное тело.",
    )


def apply_operation(shape, operation):
    """
    Применяет одну операцию к выбранным рёбрам.

    Скругление:

        {
            "kind": "fillet",
            "radius": 6.0,
            "edges": [signature, ...]
        }

    Фаска 45°:

        {
            "kind": "chamfer",
            "size": 3.0,
            "edges": [signature, ...]
        }
    """
    if not isinstance(operation, dict):
        raise ValueError(
            "Некорректное описание операции обработки."
        )

    enabled = operation.get(
        "enabled",
        True,
    )

    if enabled is False:
        return shape

    edges = resolve_operation_edges(
        shape,
        operation,
    )

    if not edges:
        return shape

    kind = str(
        operation.get(
            "kind",
            operation.get(
                "type",
                "fillet",
            ),
        )
    ).strip().lower()

    if kind in {
        "fillet",
        "radius",
        "round",
        "rounding",
        "r",
        "r3",
        "r6",
        "r9",
        "r12",
    }:
        default_radius = None

        radius_by_name = {
            "r3": 3.0,
            "r6": 6.0,
            "r9": 9.0,
            "r12": 12.0,
        }

        if kind in radius_by_name:
            default_radius = radius_by_name[kind]

        if default_radius is not None and not any(
            name in operation
            for name in (
                "radius",
                "size",
                "value",
            )
        ):
            radius = default_radius
        else:
            radius = read_positive_value(
                operation,
                (
                    "radius",
                    "size",
                    "value",
                ),
                "радиус скругления",
            )

        return apply_fillet(
            shape,
            edges,
            radius,
        )

    if kind in {
        "chamfer",
        "bevel",
        "z",
        "z-chamfer",
        "z_chamfer",
    }:
        size = read_positive_value(
            operation,
            (
                "size",
                "distance",
                "radius",
                "value",
            ),
            "размер фаски",
        )

        return apply_chamfer(
            shape,
            edges,
            size,
        )

    raise ValueError(
        f"Неизвестный тип обработки: {kind}"
    )


# ======================================================================
# ПОЛНОЕ ПОСТРОЕНИЕ МОДЕЛИ
# ======================================================================

def build_body(model):
    """
    Полностью перестраивает итоговое CAD-тело.

    Последовательность:

    1. Создаётся полнотелая столешница.
    2. Выполняются вырезы мойки и варочной панели.
    3. Последовательно применяются фаски и скругления.
    4. Возвращается единое итоговое CAD-тело.
    """
    shape = build_base_body(model)

    operations = model.get(
        "operations",
        [],
    )

    if operations is None:
        operations = []

    if not isinstance(operations, (list, tuple)):
        raise ValueError(
            "Список операций имеет некорректный формат."
        )

    for operation_index, operation in enumerate(operations):
        try:
            shape = apply_operation(
                shape,
                operation,
            )
        except Exception as error:
            raise ValueError(
                f"Не удалось выполнить обработку кромки "
                f"№{operation_index + 1}: {error}"
            ) from error

    return validate(
        shape,
        "Итоговое тело столешницы некорректно.",
    )


# ======================================================================
# ТРИАНГУЛЯЦИЯ ДЛЯ VIEWPORT
# ======================================================================

def get_face_triangulation(face, location):
    """
    Получает триангуляцию грани с поддержкой разных OCP.
    """
    static_method = getattr(
        BRep_Tool,
        "Triangulation_s",
        None,
    )

    if callable(static_method):
        return static_method(
            face,
            location,
        )

    regular_method = getattr(
        BRep_Tool,
        "Triangulation",
        None,
    )

    if callable(regular_method):
        return regular_method(
            face,
            location,
        )

    raise RuntimeError(
        "В установленной версии OCP отсутствует "
        "BRep_Tool.Triangulation."
    )


def get_triangle_indices(triangulation, triangle_index):
    """
    Возвращает три индекса вершин треугольника.
    """
    try:
        triangle = triangulation.Triangle(
            triangle_index
        )
    except AttributeError:
        triangles = triangulation.Triangles()
        triangle = triangles.Value(
            triangle_index
        )

    get_method = getattr(
        triangle,
        "Get",
        None,
    )

    if callable(get_method):
        values = get_method()

        return (
            int(values[0]),
            int(values[1]),
            int(values[2]),
        )

    value_method = getattr(
        triangle,
        "Value",
        None,
    )

    if callable(value_method):
        return (
            int(value_method(1)),
            int(value_method(2)),
            int(value_method(3)),
        )

    raise RuntimeError(
        "Не удалось получить индексы треугольника."
    )


def get_mesh_node(triangulation, node_index):
    """
    Возвращает узел триангуляции.
    """
    node_method = getattr(
        triangulation,
        "Node",
        None,
    )

    if callable(node_method):
        return node_method(
            node_index
        )

    nodes_method = getattr(
        triangulation,
        "Nodes",
        None,
    )

    if callable(nodes_method):
        nodes = nodes_method()

        return nodes.Value(
            node_index
        )

    raise RuntimeError(
        "Не удалось получить вершину триангуляции."
    )


def calculate_triangle_normal(points):
    """
    Вычисляет нормаль треугольника.
    """
    vector_u = (
        points[1][0] - points[0][0],
        points[1][1] - points[0][1],
        points[1][2] - points[0][2],
    )

    vector_v = (
        points[2][0] - points[0][0],
        points[2][1] - points[0][1],
        points[2][2] - points[0][2],
    )

    normal = (
        vector_u[1] * vector_v[2]
        - vector_u[2] * vector_v[1],

        vector_u[2] * vector_v[0]
        - vector_u[0] * vector_v[2],

        vector_u[0] * vector_v[1]
        - vector_u[1] * vector_v[0],
    )

    normal_length = math.sqrt(
        normal[0] * normal[0]
        + normal[1] * normal[1]
        + normal[2] * normal[2]
    )

    if normal_length <= TOLERANCE:
        return None

    return (
        normal[0] / normal_length,
        normal[1] / normal_length,
        normal[2] / normal_length,
    )


def triangulate_shape(
    shape,
    linear_deflection=0.35,
    angular_deflection=0.18,
):
    """
    Триангулирует итоговое CAD-тело.

    В результат входят все поверхности:

    - верхняя поверхность;
    - нижняя поверхность;
    - наружные боковые поверхности;
    - поверхности вырезов;
    - поверхности фасок;
    - поверхности скруглений.
    """
    validate(
        shape,
        "Нельзя триангулировать некорректное тело.",
    )

    try:
        linear_deflection = float(
            linear_deflection
        )

        angular_deflection = float(
            angular_deflection
        )
    except (TypeError, ValueError) as error:
        raise ValueError(
            "Некорректные параметры триангуляции."
        ) from error

    linear_deflection = max(
        0.01,
        linear_deflection,
    )

    angular_deflection = max(
        0.01,
        angular_deflection,
    )

    try:
        mesh = BRepMesh_IncrementalMesh(
            shape,
            linear_deflection,
            False,
            angular_deflection,
            True,
        )

        perform_method = getattr(
            mesh,
            "Perform",
            None,
        )

        if callable(perform_method):
            perform_method()

    except RuntimeError as error:
        raise ValueError(
            "OpenCascade не смог создать сетку тела."
        ) from error

    result = []

    explorer = TopExp_Explorer(
        shape,
        TopAbs_FACE,
    )

    while explorer.More():
        face = to_topods_face(
            explorer.Current()
        )

        location = TopLoc_Location()

        triangulation = get_face_triangulation(
            face,
            location,
        )

        triangulation_is_null = True

        if triangulation is not None:
            is_null_method = getattr(
                triangulation,
                "IsNull",
                None,
            )

            if callable(is_null_method):
                triangulation_is_null = is_null_method()
            else:
                triangulation_is_null = False

        if (
            triangulation is not None
            and not triangulation_is_null
        ):
            transformation = location.Transformation()

            reverse = (
                face.Orientation()
                == TopAbs_REVERSED
            )

            triangle_count = int(
                triangulation.NbTriangles()
            )

            for triangle_index in range(
                1,
                triangle_count + 1,
            ):
                (
                    first_index,
                    second_index,
                    third_index,
                ) = get_triangle_indices(
                    triangulation,
                    triangle_index,
                )

                if reverse:
                    second_index, third_index = (
                        third_index,
                        second_index,
                    )

                node_indices = (
                    first_index,
                    second_index,
                    third_index,
                )

                points = []

                for node_index in node_indices:
                    node = get_mesh_node(
                        triangulation,
                        node_index,
                    )

                    transformed_node = node.Transformed(
                        transformation
                    )

                    points.append(
                        point_tuple(
                            transformed_node
                        )
                    )

                normal = calculate_triangle_normal(
                    points
                )

                if normal is None:
                    continue

                result.append(
                    {
                        "points": points,
                        "normal": normal,
                    }
                )

        explorer.Next()

    if not result:
        raise ValueError(
            "Не удалось создать треугольную сетку тела."
        )

    return result