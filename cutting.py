from collections import Counter
from dataclasses import dataclass, field
from itertools import product
import math

from models.countertop import regions


QUARTZ_GAP = 8.0
ACRYLIC_GAP = 10.0

MAX_PIECE_LENGTH = 2700.0
MIN_PIECE_LENGTH = 250.0

EPS = 0.001


@dataclass
class Piece:
    id: str
    region: str
    name: str
    origin: tuple
    u: tuple
    v: tuple
    width: float
    depth: float
    offset: float = 0.0
    cutouts: list = field(default_factory=list)


@dataclass(frozen=True)
class Sheet:
    width: float
    height: float
    kind: str
    units: int


@dataclass
class Placement:
    piece: Piece
    slab: int
    x: float
    y: float
    w: float
    h: float
    rotated: bool = False


@dataclass
class CuttingPlan:
    material_type: str
    sheets: list
    placements: list
    seams: list
    purchase_units: int

    @property
    def slab_count(self):
        return len(self.sheets)

    @property
    def slab_width(self):
        if not self.sheets:
            return 0.0
        return max(sheet.width for sheet in self.sheets)

    @property
    def slab_height(self):
        if not self.sheets:
            return 0.0
        return max(sheet.height for sheet in self.sheets)

    @property
    def is_half(self):
        return (
            self.material_type == "agglomerate"
            and bool(self.sheets)
            and all(
                sheet.kind == "quartz_half"
                for sheet in self.sheets
            )
        )

    @property
    def material_text(self):
        counts = Counter(sheet.kind for sheet in self.sheets)

        if self.material_type == "agglomerate":
            parts = []

            half_count = counts.get("quartz_half", 0)
            full_count = counts.get("quartz_full", 0)

            if full_count:
                parts.append(
                    f"{full_count} слэб(а) 3200 × 1600 мм"
                )

            if half_count:
                parts.append(
                    f"{half_count} половин(ы) "
                    f"слэба 3200 × 800 мм"
                )

            return " + ".join(parts)

        parts = []

        for length in (920, 1840, 2760, 3680):
            kind = f"acrylic_{length}"
            count = counts.get(kind, 0)

            if count:
                parts.append(
                    f"{count} лист(а) {length} × 760 мм"
                )

        return " + ".join(parts)


@dataclass
class _FreeRectangle:
    x: float
    y: float
    w: float
    h: float


def _local_x(point, region):
    ox, oy = region["origin"]
    ux, uy = region["u"]

    return (
        (point[0] - ox) * ux
        + (point[1] - oy) * uy
    )


def _add_candidate(container, value, penalty, total):
    value = float(value)

    if value <= MIN_PIECE_LENGTH:
        return

    if value >= total - MIN_PIECE_LENGTH:
        return

    key = round(value, 3)

    old_penalty = container.get(key)

    if old_penalty is None or penalty < old_penalty:
        container[key] = penalty


def _seam_candidates(model, region, helpful_lengths):
    total = float(region["width"])
    result = {}

    for cutout in model.get("cutouts", []):
        if cutout.get("kind") != "hob":
            continue

        if cutout.get("region") != region["id"]:
            continue

        x = _local_x(cutout["origin"], region)
        width = float(cutout.get("width", 0.0))

        # Начало и конец варочной панели предпочтительнее.
        _add_candidate(result, x, 0, total)
        _add_candidate(result, x + width, 0, total)

        # Центр варочной панели допустим, но менее желателен.
        _add_candidate(
            result,
            x + width / 2.0,
            1,
            total,
        )

    for length in helpful_lengths:
        position = float(length)

        while position < total:
            _add_candidate(
                result,
                position,
                20,
                total,
            )
            _add_candidate(
                result,
                total - position,
                20,
                total,
            )
            position += float(length)

    return result


def _layout_candidates(model, region, helpful_lengths):
    total = float(region["width"])

    piece_count = max(
        1,
        math.ceil(total / MAX_PIECE_LENGTH),
    )

    if piece_count == 1:
        return [([], 0.0)]

    point_penalties = _seam_candidates(
        model,
        region,
        helpful_lengths,
    )

    for k in range(1, piece_count):
        ideal = total * k / piece_count
        _add_candidate(
            point_penalties,
            ideal,
            10,
            total,
        )

    pools = []

    for k in range(1, piece_count):
        ideal = total * k / piece_count

        low = max(
            k * MIN_PIECE_LENGTH,
            total
            - (piece_count - k)
            * MAX_PIECE_LENGTH,
        )

        high = min(
            k * MAX_PIECE_LENGTH,
            total
            - (piece_count - k)
            * MIN_PIECE_LENGTH,
        )

        values = [
            value
            for value in point_penalties
            if low - EPS <= value <= high + EPS
        ]

        values.sort(
            key=lambda value: (
                point_penalties[value],
                abs(value - ideal),
            )
        )

        pools.append(values[:12])

    layouts = {}

    for values in product(*pools):
        cuts = tuple(sorted(float(x) for x in values))

        if len(set(round(x, 3) for x in cuts)) != len(cuts):
            continue

        points = (0.0,) + cuts + (total,)
        lengths = [
            b - a
            for a, b in zip(points, points[1:])
        ]

        if any(
            length > MAX_PIECE_LENGTH + EPS
            for length in lengths
        ):
            continue

        if any(
            length < MIN_PIECE_LENGTH - EPS
            for length in lengths
        ):
            continue

        seam_penalty = sum(
            point_penalties[round(x, 3)]
            for x in cuts
        )

        balance_penalty = sum(
            abs(
                x
                - total * k / piece_count
            )
            for k, x in enumerate(cuts, 1)
        )

        layouts[cuts] = (
            seam_penalty,
            balance_penalty,
        )

    if not layouts:
        equal_cuts = tuple(
            total * k / piece_count
            for k in range(1, piece_count)
        )

        layouts[equal_cuts] = (1000.0, 0.0)

    ordered = sorted(
        layouts.items(),
        key=lambda item: (
            item[1][0],
            item[1][1],
        ),
    )

    return [
        (list(cuts), score[0])
        for cuts, score in ordered[:32]
    ]


def _clip_cutouts(model, region, start, end):
    result = []
    ux, uy = region["u"]

    for cutout in model.get("cutouts", []):
        if cutout.get("region") != region["id"]:
            continue

        x = _local_x(cutout["origin"], region)
        width = float(cutout.get("width", 0.0))

        left = max(start, x)
        right = min(end, x + width)

        if right - left <= EPS:
            continue

        clipped = dict(cutout)

        shift = left - x
        old_origin = cutout["origin"]

        clipped["origin"] = (
            old_origin[0] + ux * shift,
            old_origin[1] + uy * shift,
        )
        clipped["width"] = right - left

        result.append(clipped)

    return result


def _make_pieces(model, region, cuts):
    points = [
        0.0,
        *cuts,
        float(region["width"]),
    ]

    result = []

    ox, oy = region["origin"]
    ux, uy = region["u"]

    for number, (start, end) in enumerate(
        zip(points, points[1:]),
        1,
    ):
        origin = (
            ox + ux * start,
            oy + uy * start,
        )

        piece = Piece(
            id=f"{region['id']}-{number}",
            region=region["id"],
            name=region["name"],
            origin=origin,
            u=tuple(region["u"]),
            v=tuple(region["v"]),
            width=end - start,
            depth=float(region["depth"]),
            offset=start,
            cutouts=_clip_cutouts(
                model,
                region,
                start,
                end,
            ),
        )

        result.append(piece)

    return result


def _split_variants(model, region, helpful_lengths):
    result = []

    for cuts, seam_penalty in _layout_candidates(
        model,
        region,
        helpful_lengths,
    ):
        result.append(
            (
                _make_pieces(model, region, cuts),
                seam_penalty,
            )
        )

    return result


def _intersects(a, x, y, w, h):
    return not (
        x + w <= a.x + EPS
        or a.x + a.w <= x + EPS
        or y + h <= a.y + EPS
        or a.y + a.h <= y + EPS
    )


def _prune_rectangles(rectangles):
    unique = []

    for rectangle in rectangles:
        if rectangle.w <= EPS or rectangle.h <= EPS:
            continue

        duplicate = any(
            abs(rectangle.x - other.x) <= EPS
            and abs(rectangle.y - other.y) <= EPS
            and abs(rectangle.w - other.w) <= EPS
            and abs(rectangle.h - other.h) <= EPS
            for other in unique
        )

        if not duplicate:
            unique.append(rectangle)

    result = []

    for i, rectangle in enumerate(unique):
        contained = False

        for j, other in enumerate(unique):
            if i == j:
                continue

            inside = (
                rectangle.x >= other.x - EPS
                and rectangle.y >= other.y - EPS
                and rectangle.x + rectangle.w
                <= other.x + other.w + EPS
                and rectangle.y + rectangle.h
                <= other.y + other.h + EPS
            )

            strictly_smaller = (
                rectangle.w < other.w - EPS
                or rectangle.h < other.h - EPS
                or rectangle.x > other.x + EPS
                or rectangle.y > other.y + EPS
            )

            if inside and strictly_smaller:
                contained = True
                break

        if not contained:
            result.append(rectangle)

    return result


def _occupy(rectangles, x, y, w, h):
    result = []

    used_right = x + w
    used_bottom = y + h

    for rectangle in rectangles:
        if not _intersects(
            rectangle,
            x,
            y,
            w,
            h,
        ):
            result.append(rectangle)
            continue

        rect_right = rectangle.x + rectangle.w
        rect_bottom = rectangle.y + rectangle.h

        if x > rectangle.x + EPS:
            result.append(
                _FreeRectangle(
                    rectangle.x,
                    rectangle.y,
                    x - rectangle.x,
                    rectangle.h,
                )
            )

        if used_right < rect_right - EPS:
            result.append(
                _FreeRectangle(
                    used_right,
                    rectangle.y,
                    rect_right - used_right,
                    rectangle.h,
                )
            )

        if y > rectangle.y + EPS:
            result.append(
                _FreeRectangle(
                    rectangle.x,
                    rectangle.y,
                    rectangle.w,
                    y - rectangle.y,
                )
            )

        if used_bottom < rect_bottom - EPS:
            result.append(
                _FreeRectangle(
                    rectangle.x,
                    used_bottom,
                    rectangle.w,
                    rect_bottom - used_bottom,
                )
            )

    return _prune_rectangles(result)


def _packing_orders(pieces):
    return [
        sorted(
            pieces,
            key=lambda piece: (
                piece.width * piece.depth,
                max(piece.width, piece.depth),
            ),
            reverse=True,
        ),
        sorted(
            pieces,
            key=lambda piece: max(
                piece.width,
                piece.depth,
            ),
            reverse=True,
        ),
        sorted(
            pieces,
            key=lambda piece: piece.width,
            reverse=True,
        ),
        sorted(
            pieces,
            key=lambda piece: piece.depth,
            reverse=True,
        ),
    ]


def _pack_on_sheets(pieces, sheets, gap):
    if not pieces or not sheets:
        return None

    best_result = None
    best_score = None

    for order in _packing_orders(pieces):
        for prefer_open_sheets in (True, False):
            free_rectangles = [
                [
                    _FreeRectangle(
                        0.0,
                        0.0,
                        sheet.width + gap,
                        sheet.height + gap,
                    )
                ]
                for sheet in sheets
            ]

            placements = []
            used_sheets = set()
            failed = False

            for piece in order:
                choices = []

                for sheet_index, sheet in enumerate(sheets):
                    for rotated in (False, True):
                        if rotated:
                            width = piece.depth
                            height = piece.width
                        else:
                            width = piece.width
                            height = piece.depth

                        occupied_width = width + gap
                        occupied_height = height + gap

                        for rect_index, rectangle in enumerate(
                            free_rectangles[sheet_index]
                        ):
                            if (
                                occupied_width
                                > rectangle.w + EPS
                            ):
                                continue

                            if (
                                occupied_height
                                > rectangle.h + EPS
                            ):
                                continue

                            open_penalty = (
                                0
                                if sheet_index in used_sheets
                                else 1
                            )

                            if not prefer_open_sheets:
                                open_penalty = 0

                            remaining_area = (
                                rectangle.w * rectangle.h
                                - occupied_width
                                * occupied_height
                            )

                            short_side = min(
                                rectangle.w
                                - occupied_width,
                                rectangle.h
                                - occupied_height,
                            )

                            choices.append(
                                (
                                    open_penalty,
                                    remaining_area,
                                    short_side,
                                    sheet.width
                                    * sheet.height,
                                    sheet_index,
                                    rect_index,
                                    rotated,
                                    width,
                                    height,
                                    rectangle.x,
                                    rectangle.y,
                                    occupied_width,
                                    occupied_height,
                                )
                            )

                if not choices:
                    failed = True
                    break

                choice = min(choices)

                (
                    _,
                    _,
                    _,
                    _,
                    sheet_index,
                    rect_index,
                    rotated,
                    width,
                    height,
                    x,
                    y,
                    occupied_width,
                    occupied_height,
                ) = choice

                free_rectangles[sheet_index] = _occupy(
                    free_rectangles[sheet_index],
                    x,
                    y,
                    occupied_width,
                    occupied_height,
                )

                used_sheets.add(sheet_index)

                placements.append(
                    Placement(
                        piece=piece,
                        slab=sheet_index,
                        x=x,
                        y=y,
                        w=width,
                        h=height,
                        rotated=rotated,
                    )
                )

            if failed:
                continue

            used_indexes = sorted(used_sheets)
            index_map = {
                old_index: new_index
                for new_index, old_index
                in enumerate(used_indexes)
            }

            actual_sheets = [
                sheets[index]
                for index in used_indexes
            ]

            actual_placements = [
                Placement(
                    piece=placement.piece,
                    slab=index_map[placement.slab],
                    x=placement.x,
                    y=placement.y,
                    w=placement.w,
                    h=placement.h,
                    rotated=placement.rotated,
                )
                for placement in placements
            ]

            purchased_area = sum(
                sheet.width * sheet.height
                for sheet in actual_sheets
            )

            score = (
                purchased_area,
                len(actual_sheets),
            )

            if best_score is None or score < best_score:
                best_score = score
                best_result = (
                    actual_placements,
                    actual_sheets,
                )

    return best_result


def _quartz_piece_units(piece):
    half_fits = (
        piece.width <= 3200.0 + EPS
        and piece.depth <= 800.0 + EPS
    ) or (
        piece.depth <= 3200.0 + EPS
        and piece.width <= 800.0 + EPS
    )

    if half_fits:
        return 1

    full_fits = (
        piece.width <= 3200.0 + EPS
        and piece.depth <= 1600.0 + EPS
    ) or (
        piece.depth <= 3200.0 + EPS
        and piece.width <= 1600.0 + EPS
    )

    if full_fits:
        return 2

    raise ValueError(
        f"Деталь {piece.name} размером "
        f"{piece.width:.0f} × {piece.depth:.0f} мм "
        f"не помещается в слэб 3200 × 1600 мм."
    )


def _best_quartz_pack(pieces):
    unit_area = 3200.0 * 800.0

    minimum_units = max(
        1,
        math.ceil(
            sum(
                piece.width * piece.depth
                for piece in pieces
            )
            / unit_area
        ),
    )

    maximum_units = sum(
        _quartz_piece_units(piece)
        for piece in pieces
    )

    for units in range(
        minimum_units,
        maximum_units + 1,
    ):
        candidates = []

        for full_count in range(
            units // 2 + 1
        ):
            half_count = units - full_count * 2

            sheets = [
                Sheet(
                    3200.0,
                    1600.0,
                    "quartz_full",
                    2,
                )
                for _ in range(full_count)
            ]

            sheets.extend(
                Sheet(
                    3200.0,
                    800.0,
                    "quartz_half",
                    1,
                )
                for _ in range(half_count)
            )

            packed = _pack_on_sheets(
                pieces,
                sheets,
                QUARTZ_GAP,
            )

            if packed is None:
                continue

            placements, actual_sheets = packed

            actual_units = sum(
                sheet.units
                for sheet in actual_sheets
            )

            candidates.append(
                (
                    actual_units,
                    len(actual_sheets),
                    placements,
                    actual_sheets,
                )
            )

        if candidates:
            best = min(
                candidates,
                key=lambda value: (
                    value[0],
                    value[1],
                ),
            )

            return best[2], best[3], best[0]

    return None


def _acrylic_piece_units(piece):
    formats = (
        (920.0, 1),
        (1840.0, 2),
        (2760.0, 3),
        (3680.0, 4),
    )

    for length, units in formats:
        fits = (
            piece.width <= length + EPS
            and piece.depth <= 760.0 + EPS
        ) or (
            piece.depth <= length + EPS
            and piece.width <= 760.0 + EPS
        )

        if fits:
            return units

    raise ValueError(
        f"Деталь {piece.name} размером "
        f"{piece.width:.0f} × {piece.depth:.0f} мм "
        f"не помещается в акриловый лист."
    )


def _best_acrylic_pack(pieces):
    unit_area = 920.0 * 760.0

    minimum_units = max(
        1,
        math.ceil(
            sum(
                piece.width * piece.depth
                for piece in pieces
            )
            / unit_area
        ),
    )

    maximum_units = sum(
        _acrylic_piece_units(piece)
        for piece in pieces
    )

    for units in range(
        minimum_units,
        maximum_units + 1,
    ):
        candidates = []

        for count_3680 in range(
            units // 4 + 1
        ):
            rest_after_3680 = (
                units - count_3680 * 4
            )

            for count_2760 in range(
                rest_after_3680 // 3 + 1
            ):
                rest_after_2760 = (
                    rest_after_3680
                    - count_2760 * 3
                )

                for count_1840 in range(
                    rest_after_2760 // 2 + 1
                ):
                    count_920 = (
                        rest_after_2760
                        - count_1840 * 2
                    )

                    sheets = []

                    sheets.extend(
                        Sheet(
                            3680.0,
                            760.0,
                            "acrylic_3680",
                            4,
                        )
                        for _ in range(count_3680)
                    )

                    sheets.extend(
                        Sheet(
                            2760.0,
                            760.0,
                            "acrylic_2760",
                            3,
                        )
                        for _ in range(count_2760)
                    )

                    sheets.extend(
                        Sheet(
                            1840.0,
                            760.0,
                            "acrylic_1840",
                            2,
                        )
                        for _ in range(count_1840)
                    )

                    sheets.extend(
                        Sheet(
                            920.0,
                            760.0,
                            "acrylic_920",
                            1,
                        )
                        for _ in range(count_920)
                    )

                    packed = _pack_on_sheets(
                        pieces,
                        sheets,
                        ACRYLIC_GAP,
                    )

                    if packed is None:
                        continue

                    placements, actual_sheets = packed

                    actual_units = sum(
                        sheet.units
                        for sheet in actual_sheets
                    )

                    candidates.append(
                        (
                            actual_units,
                            len(actual_sheets),
                            placements,
                            actual_sheets,
                        )
                    )

        if candidates:
            best = min(
                candidates,
                key=lambda value: (
                    value[0],
                    value[1],
                ),
            )

            return best[2], best[3], best[0]

    return None


def _build_seams(pieces):
    groups = {}

    for piece in pieces:
        groups.setdefault(
            piece.region,
            [],
        ).append(piece)

    seams = []

    for group in groups.values():
        ordered = sorted(
            group,
            key=lambda piece: piece.offset,
        )

        for piece in ordered[1:]:
            seams.append(
                (
                    piece.origin,
                    piece.v,
                    piece.depth,
                )
            )

    return seams


def build_plan(model, material_type="agglomerate"):
    material_type = str(
        material_type or "agglomerate"
    ).strip().lower()

    if material_type in (
        "acrylic",
        "акрил",
    ):
        material_type = "acrylic"
        helpful_lengths = (
            920.0,
            1840.0,
            2760.0,
            3680.0,
        )
    else:
        material_type = "agglomerate"
        helpful_lengths = (
            800.0,
            1600.0,
            3200.0,
        )

    model_regions = list(regions(model))

    if not model_regions:
        raise ValueError(
            "В модели отсутствуют детали для раскроя."
        )

    states = [
        (
            [],
            0.0,
        )
    ]

    for region in model_regions:
        variants = _split_variants(
            model,
            region,
            helpful_lengths,
        )

        new_states = []

        for old_pieces, old_penalty in states:
            for region_pieces, region_penalty in variants:
                new_states.append(
                    (
                        old_pieces + region_pieces,
                        old_penalty + region_penalty,
                    )
                )

        new_states.sort(
            key=lambda state: state[1]
        )

        # Ограничение защищает интерфейс от слишком
        # долгого перебора сложных многосекционных моделей.
        states = new_states[:200]

    best_plan = None
    best_score = None

    for pieces, seam_penalty in states:
        if material_type == "acrylic":
            packed = _best_acrylic_pack(pieces)
        else:
            packed = _best_quartz_pack(pieces)

        if packed is None:
            continue

        placements, sheets, purchase_units = packed

        purchased_area = sum(
            sheet.width * sheet.height
            for sheet in sheets
        )

        detail_area = sum(
            piece.width * piece.depth
            for piece in pieces
        )

        waste = purchased_area - detail_area

        score = (
            purchase_units,
            len(pieces),
            seam_penalty,
            len(sheets),
            waste,
        )

        if best_score is None or score < best_score:
            best_score = score

            best_plan = CuttingPlan(
                material_type=material_type,
                sheets=sheets,
                placements=placements,
                seams=_build_seams(pieces),
                purchase_units=purchase_units,
            )

    if best_plan is None:
        if material_type == "acrylic":
            raise ValueError(
                "Не удалось разместить детали на "
                "акриловых листах шириной 760 мм."
            )

        raise ValueError(
            "Не удалось разместить детали на "
            "кварцевых слэбах 3200 × 1600 мм."
        )

    return best_plan