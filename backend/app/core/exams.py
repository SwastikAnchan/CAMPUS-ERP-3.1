from decimal import Decimal, ROUND_CEILING, ROUND_HALF_UP
from typing import Literal, Annotated
from pydantic import BaseModel, ConfigDict, Field, model_validator
from app.models.exams import Policy, Score
from app.models.all_models import Subject, Mark
from app.models.nmam_cse import NMAMCSECurriculumEntry

Max = Annotated[int, Field(gt=0, le=10000)]
Parts = Annotated[list[Max], Field(min_length=1, max_length=100)]


class Formula(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    mse: Max = 20
    mse3: bool = False
    tasks: Parts = [4, 4, 2]
    task_weight: Max = 10
    practical: Parts = [30, 10, 10]
    experiments: Parts = [30] * 5
    lab_test: Max = 20
    experiment_weight: Max = 30
    internal: Parts = [100]


class Rules(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    default: Formula = Formula()
    cie: Max = 50
    theory: Max = 30
    practical: Max = 20
    see_raw: Max = 100
    see: Max = 50
    internal: Max = 100
    cie_min: Max = 20
    theory_min: Max = 12
    practical_min: Max = 8
    see_min: Max = 20
    total_min: Max = 40
    internal_min: Max = 40
    attendance: Max = 85
    condone: Max = 10
    grades: list[Annotated[tuple[int, str, int], Field(strict=False)]] = [
        (90, "O", 10),
        (80, "A+", 9),
        (70, "A", 8),
        (60, "B+", 7),
        (55, "B", 6),
        (50, "C", 5),
        (40, "P", 4),
        (0, "F", 0),
    ]
    rounding: Literal["exact", "nearest", "up"] = "exact"
    credit_weighted: bool = True
    alert_email: bool = False

    @model_validator(mode="after")
    def valid(self):
        if not (
            self.condone < self.attendance < 100
            and self.theory + self.practical == self.cie
            and self.cie_min <= self.cie
            and self.see_min <= self.see
            and self.internal_min <= self.internal
            and self.theory_min <= self.theory
            and self.practical_min <= self.practical
            and self.total_min <= self.see + self.cie
        ):
            raise ValueError("Invalid thresholds or component weights")
        limits = [g[0] for g in self.grades]
        if (
            not limits
            or limits != sorted(set(limits), reverse=True)
            or limits[-1] != 0
            or limits[0] > 100
            or self.grades[-1][1:] != ("F", 0)
            or any(
                not (
                    0 <= p <= 10
                    and name.isalpha()
                    or 0 <= p <= 10
                    and name.endswith("+")
                )
                or len(name) > 5
                or name in ("N", "Ab")
                for _, name, p in self.grades
            )
        ):
            raise ValueError("Use descending grade bands ending with 0 F 0")
        return self


def rules(db):
    r = Rules.model_validate(db.get(Policy, 1).rules)
    if r.default.tasks == [10, 10, 10]:
        r.default.tasks = [4, 4, 2]
    if r.default.practical == [50]:
        r.default.practical = [30, 10, 10]
    r.attendance, r.condone = 85, 10
    return r


def infer(row):
    title = row["title"].lower()
    if row["category"] == "IPCC":
        return "IPCC_PBL"
    if any(
        word in title
        for word in [
            "internship",
            "mini project",
            "mini-project",
            "seminar",
            "major project",
            "constitution of india",
            "mathematics with matlab",
            "engineering visualization",
            "environmental studies",
            "kannada",
            "bridge course",
            "employability skill development",
            "indian knowledge systems",
            "essence of indian culture",
        ]
    ):
        return "CIE_ONLY"
    if title.endswith(" lab") or "laboratory" in title:
        return "LAB"
    return "THEORY"


def components(kind, f, r):
    # Each group shares a weight. Experiment percentages are averaged equally.
    if kind == "CIE_ONLY":
        return {"INTERNAL": (f.internal, r.internal)}
    if kind == "LAB" and len(f.practical) == 3:
        return {
            name: ([m], m)
            for name, m in zip(("LAB_MSE", "CONDUCTION", "RECORD"), f.practical)
        }
    if kind == "LAB":
        return {
            "EXP": (f.experiments, f.experiment_weight),
            "LAB_MSE": ([f.lab_test], f.lab_test),
        }
    groups = {
        "MSE": ([f.mse] * (3 if f.mse3 else 2), 2 * f.mse),
        "TASK": (f.tasks, f.task_weight),
    }
    if kind == "IPCC_PBL":
        groups["PBL"] = (f.practical, r.practical)
    return groups


def key(group, i):
    return group if group in ("LAB_MSE", "CONDUCTION", "RECORD") else f"{group}{i + 1}"


def component_code(group, i, f):
    if group == "PBL" and len(f.practical) == 3:
        return ("LAB_MSE", "CONDUCTION", "RECORD")[i]
    return key(group, i)


def maxima(kind, f, r):
    result = {
        component_code(group, i, f): v
        for group, (items, _) in components(kind, f, r).items()
        for i, v in enumerate(items)
    }
    if kind in ("THEORY", "IPCC_PBL"):
        result["MSE3"] = f.mse
    if kind != "CIE_ONLY":
        result["SEE"] = r.see_raw
    return result


def value(x):
    return None if x is None else float(round(x, 6))


def calculate(kind, f, r, scores, present, total, approved=False):
    groups = components(kind, f, r)
    missing = []
    weighted = {}
    for group, (items, weight) in groups.items():
        marks = []
        for i, maximum in enumerate(items):
            code = component_code(group, i, f)
            row = scores.get(code)
            if row is None or row.status == "NOT_ENTERED":
                missing.append(code)
                continue
            marks.append(Decimal(row.score or 0) * maximum / row.maximum)
        if len(marks) != len(items):
            continue
        if group == "EXP":
            weighted[group] = (
                sum(m / x for m, x in zip(marks, items)) * weight / len(items)
            )
        else:
            weighted[group] = sum(marks) * weight / sum(items)
    integrated = kind == "IPCC_PBL"
    internal = kind == "CIE_ONLY"
    ceiling = r.internal if internal else r.cie
    theory = cie = None
    if not missing:
        raw = sum(v for k, v in weighted.items() if k != "PBL")
        possible = sum(w for k, (_, w) in groups.items() if k != "PBL")
        theory = raw * (r.theory if integrated else ceiling) / possible
        cie = theory + weighted.get("PBL", 0)
    pct = Decimal(present) * 100 / total if total else None
    critical = r.attendance - r.condone
    flag = (
        "Unknown"
        if pct is None
        else "Critical"
        if pct <= critical
        else "Warning"
        if pct < r.attendance
        else "OK"
    )
    see = scores.get("SEE") if not internal else None
    scaled = (
        Decimal(see.score) * r.see / Decimal(see.maximum)
        if see and see.score is not None
        else None
    )
    final = (
        cie
        if internal
        else cie + scaled
        if cie is not None and scaled is not None
        else None
    )
    grade = None
    points = 0
    reason = ""
    if flag == "Critical" and not internal:
        grade, reason = "N", "Attendance shortage"
    elif missing:
        reason = "Missing " + ", ".join(missing)
    elif cie < (r.internal_min if internal else r.cie_min):
        grade, reason = ("F" if internal else "N"), "CIE minimum"
    elif integrated and (theory < r.theory_min or weighted["PBL"] < r.practical_min):
        grade, reason = "N", "IPCC component minimum"
    elif not internal and flag == "Unknown":
        reason = "Attendance pending"
    elif not internal and flag == "Warning" and not approved:
        reason = "Condonation required"
    elif see and see.status == "ABSENT":
        grade, reason = "Ab", "Absent"
    elif final is None:
        reason = "SEE pending"
    elif not internal and (scaled < r.see_min or final < r.total_min):
        grade, reason = "F", "SEE or total minimum"
    else:
        percent = final * 100 / (ceiling if internal else ceiling + r.see)
        if r.rounding != "exact":
            percent = percent.to_integral_value(
                rounding=ROUND_CEILING if r.rounding == "up" else ROUND_HALF_UP
            )
        grade, points = next(
            (g, p) for threshold, g, p in r.grades if percent >= threshold
        )
    return dict(
        cie=value(cie),
        maximum=ceiling,
        breakdown={k: value(v) for k, v in weighted.items()},
        theory=value(theory) if integrated else None,
        attendance=value(pct),
        flag=flag,
        approved=approved,
        see=value(scaled),
        raw=value(see.score) if see else None,
        total=value(final),
        grade=grade,
        points=points,
        reason=reason,
    )


def gpa(rows, weighted=True):
    weights = [row["credits"] if weighted else 1 for row in rows]
    return (
        round(sum(row["points"] * w for row, w in zip(rows, weights)) / sum(weights), 2)
        if sum(weights)
        else None
    )


def visible_internal_scores(active_subjects=None):
    """Reports default to published marks. Student views can include active locks."""
    visible = Score.published
    if active_subjects is not None:
        visible = visible | (Score.locked & Score.subject_id.in_(active_subjects))
    return visible & (Score.code != "SEE") & (Score.status != "NOT_ENTERED")


def migrate_mark(db, mark):
    code = mark.assessment_type.value
    row = (
        db.query(Score)
        .filter_by(student_id=mark.student_id, subject_id=mark.subject_id, code=code)
        .first()
    )
    if row and row.legacy_id != mark.id:
        return
    if not row:
        row = Score(
            student_id=mark.student_id,
            subject_id=mark.subject_id,
            code=code,
            legacy_id=mark.id,
        )
        db.add(row)
    row.maximum = mark.maximum_marks
    row.score = mark.marks
    row.status = "ENTERED"
    row.locked = mark.is_locked
    # Importing an old mark is not an Examination Cell publication.
    row.published = False
    db.flush()


def upgrade(db):
    if not db.get(Policy, 1):
        db.add(Policy(id=1, rules=Rules().model_dump(mode="json")))
    for subject, entry in (
        db.query(Subject, NMAMCSECurriculumEntry)
        .join(NMAMCSECurriculumEntry, NMAMCSECurriculumEntry.subject_id == Subject.id)
        .filter(Subject.formula == None)
    ):
        subject.course_type = infer(entry.details)
    for mark in (
        db.query(Mark)
        .outerjoin(Score, Score.legacy_id == Mark.id)
        .filter(Score.id == None)
    ):
        migrate_mark(db, mark)
    db.flush()
