"""
CTGov chunk renderers for KScribe semantic search.

Each trial is split into five chunk types. Each renderer produces natural-language
prose suitable for embedding; the prose is what gets stored and retrieved.

Chunk types:
  design_rationale   — Phase, study type, design parameters, arms, interventions,
                       enrollment, conditions, sponsor.
  endpoints          — Primary and secondary outcomes with time frames and descriptions.
  eligibility        — Demographics header followed by verbatim eligibility criteria text.
  results_and_safety — Participant flow, primary/secondary outcome results, and adverse
                       event summary; omitted when has_results is False.
  context            — Sponsor, collaborators, countries, status, completion year,
                       secondary identifiers.
"""

from typing import Any, Dict, List, Optional


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _str(value: Any) -> Optional[str]:
    """Return stripped string or None for falsy/whitespace-only values."""
    if value is None:
        return None
    s = str(value).strip()
    return s if s else None


def _join(items: List[str], sep: str = ", ") -> Optional[str]:
    """Join non-empty strings; return None when nothing survives."""
    cleaned = [s for s in items if _str(s)]
    return sep.join(cleaned) if cleaned else None


def _sponsor_class_label(sponsor_class: Optional[str]) -> Optional[str]:
    labels = {
        "INDUSTRY": "industry",
        "NIH": "NIH",
        "OTHER_GOV": "government",
        "OTHER": "other",
    }
    if sponsor_class is None:
        return None
    return labels.get(str(sponsor_class).upper(), str(sponsor_class).lower())


# ---------------------------------------------------------------------------
# 1. Design rationale
# ---------------------------------------------------------------------------

def render_design_rationale(trial_data: Dict[str, Any]) -> str:
    """
    Prose covering phase, study type, design, arms, interventions, enrollment,
    conditions, and sponsor. Target 200-600 tokens.
    """
    parts: List[str] = []

    nct_id = _str(trial_data.get("nct_id"))
    phase = _str(trial_data.get("phase_normalized") or trial_data.get("phase"))
    study_type = _str(trial_data.get("study_type"))
    conditions = [_str(c) for c in trial_data.get("conditions", []) if _str(c)]
    lead_sponsor = _str(trial_data.get("lead_sponsor"))
    sponsor_class = _str(trial_data.get("sponsor_class"))
    enrollment = trial_data.get("enrollment")
    enrollment_type = _str(trial_data.get("enrollment_type"))

    # ── Study design block ──────────────────────────────────────────────────
    study_design = trial_data.get("study_design") or []
    design = study_design[0] if study_design else {}

    allocation = _str(design.get("allocation"))
    intervention_model = _str(design.get("intervention_model"))
    primary_purpose = _str(design.get("primary_purpose"))
    masking = _str(design.get("masking"))
    masking_description = _str(design.get("masking_description"))
    model_description = _str(design.get("intervention_model_description"))

    # ── Opening sentence ────────────────────────────────────────────────────
    opening_fragments: List[str] = []
    if phase:
        opening_fragments.append(phase)
    if allocation:
        opening_fragments.append(allocation.lower())
    if masking and masking.lower() not in ("none", "no masking", "open label", "open"):
        opening_fragments.append(masking.lower() + " masking")
    if study_type:
        opening_fragments.append(study_type.lower() + " study")

    opening = " ".join(opening_fragments).strip()
    if not opening:
        opening = "Clinical study"

    # Capitalise first character
    opening = opening[0].upper() + opening[1:]

    if nct_id:
        opening += f" ({nct_id})"

    if conditions:
        cond_str = _join(conditions)
        opening += f" evaluating interventions in patients with {cond_str}."
    else:
        opening += "."

    parts.append(opening)

    # ── Interventions ───────────────────────────────────────────────────────
    interventions = trial_data.get("interventions") or []
    interv_by_type: Dict[str, List[str]] = {}
    for iv in interventions:
        name = _str(iv.get("intervention_name"))
        itype = _str(iv.get("intervention_type")) or "intervention"
        if name:
            interv_by_type.setdefault(itype, []).append(name)

    if interv_by_type:
        interv_sentences: List[str] = []
        for itype, names in interv_by_type.items():
            interv_sentences.append(f"{itype.lower()}: {_join(names)}")
        parts.append("Interventions — " + "; ".join(interv_sentences) + ".")

    # ── Design details ──────────────────────────────────────────────────────
    design_details: List[str] = []
    if intervention_model:
        detail = intervention_model
        if model_description:
            detail += f" ({model_description})"
        design_details.append(f"model: {detail}")
    if primary_purpose:
        design_details.append(f"primary purpose: {primary_purpose.lower()}")
    if masking_description and masking:
        design_details.append(f"masking: {masking_description}")
    elif masking:
        design_details.append(f"masking: {masking}")

    if design_details:
        parts.append("Design — " + "; ".join(design_details) + ".")

    # ── Arms / groups ───────────────────────────────────────────────────────
    design_groups = trial_data.get("design_groups") or []
    arm_sentences: List[str] = []
    for g in design_groups:
        title = _str(g.get("group_title"))
        gtype = _str(g.get("group_type"))
        desc = _str(g.get("group_description"))
        if not title:
            continue
        arm = f"{gtype} — {title}" if gtype else title
        if desc:
            arm += f": {desc}"
        arm_sentences.append(arm)

    if arm_sentences:
        parts.append("Arms: " + "; ".join(arm_sentences) + ".")

    # ── Enrollment ──────────────────────────────────────────────────────────
    if enrollment is not None:
        enroll_str = f"Enrolled {enrollment} participants"
        if enrollment_type:
            enroll_str += f" ({enrollment_type.lower()})"
        parts.append(enroll_str + ".")

    # ── Sponsor ─────────────────────────────────────────────────────────────
    if lead_sponsor:
        sponsor_str = f"Sponsored by {lead_sponsor}"
        label = _sponsor_class_label(sponsor_class)
        if label:
            sponsor_str += f" ({label})"
        parts.append(sponsor_str + ".")

    return " ".join(parts)


# ---------------------------------------------------------------------------
# 2. Endpoints
# ---------------------------------------------------------------------------

def render_endpoints(trial_data: Dict[str, Any]) -> Optional[str]:
    """
    Prose listing primary then secondary outcomes. Returns None when no outcomes
    are present.  Target 200-800 tokens.
    """
    design_outcomes = trial_data.get("design_outcomes") or []
    if not design_outcomes:
        return None

    primary = [o for o in design_outcomes if _str(o.get("outcome_type")) == "primary"]
    secondary = [o for o in design_outcomes if _str(o.get("outcome_type")) == "secondary"]
    other = [
        o for o in design_outcomes
        if _str(o.get("outcome_type")) not in ("primary", "secondary")
        and o.get("outcome_measure")
    ]

    def _outcome_phrase(outcome: Dict[str, Any]) -> Optional[str]:
        measure = _str(outcome.get("outcome_measure"))
        if not measure:
            return None
        phrase = measure
        time_frame = _str(outcome.get("outcome_time_frame"))
        description = _str(outcome.get("outcome_description"))
        if description:
            phrase += f", defined as {description}"
        if time_frame:
            phrase += f" (assessed at {time_frame})"
        return phrase

    parts: List[str] = []

    if primary:
        phrases = [p for o in primary if (p := _outcome_phrase(o))]
        if len(phrases) == 1:
            parts.append(f"Primary endpoint: {phrases[0]}.")
        elif phrases:
            parts.append("Primary endpoints: " + "; ".join(phrases) + ".")

    if secondary:
        phrases = [p for o in secondary if (p := _outcome_phrase(o))]
        if phrases:
            parts.append("Secondary endpoints include: " + "; ".join(phrases) + ".")

    if other:
        phrases = [p for o in other if (p := _outcome_phrase(o))]
        if phrases:
            parts.append("Additional endpoints: " + "; ".join(phrases) + ".")

    if not parts:
        return None

    return " ".join(parts)


# ---------------------------------------------------------------------------
# 3. Eligibility
# ---------------------------------------------------------------------------

def render_eligibility(trial_data: Dict[str, Any]) -> Optional[str]:
    """
    Demographics header followed by verbatim eligibility criteria text.
    Returns None when no criteria text is present. Target 300-1500 tokens.
    """
    criteria = _str(trial_data.get("criteria"))
    if not criteria:
        return None

    gender = _str(trial_data.get("gender"))
    min_age = _str(trial_data.get("minimum_age"))
    max_age = _str(trial_data.get("maximum_age"))
    healthy_volunteers = trial_data.get("healthy_volunteers")

    demo_parts: List[str] = []

    if gender:
        gender_lower = gender.lower()
        if gender_lower == "all":
            demo_parts.append("all sexes")
        elif gender_lower in ("male", "female"):
            demo_parts.append(f"{gender_lower} participants only")
        else:
            demo_parts.append(gender_lower)

    if min_age and max_age:
        demo_parts.append(f"aged {min_age} to {max_age}")
    elif min_age:
        demo_parts.append(f"aged {min_age} and older")
    elif max_age:
        demo_parts.append(f"aged up to {max_age}")

    if healthy_volunteers is True:
        demo_parts.append("healthy volunteers accepted")
    elif healthy_volunteers is False:
        demo_parts.append("no healthy volunteers")

    header = "Eligibility"
    if demo_parts:
        header += ": " + ", ".join(demo_parts)
    header += "."

    return f"{header} Inclusion and exclusion criteria: {criteria}"


# ---------------------------------------------------------------------------
# 4. Results and safety
# ---------------------------------------------------------------------------

def _analysis_line(outcome: Dict[str, Any], analysis: Dict[str, Any]) -> Optional[str]:
    details: List[str] = []
    title = _str(outcome.get("title"))
    method = _str(analysis.get("method"))
    param_type = _str(analysis.get("param_type"))
    param_value = _str(analysis.get("param_value"))
    dispersion_type = _str(analysis.get("dispersion_type"))
    dispersion_value = _str(analysis.get("dispersion_value"))
    p_value = _str(analysis.get("p_value"))
    p_modifier = _str(analysis.get("p_value_modifier"))
    ci_percent = _str(analysis.get("ci_percent"))
    ci_lower = _str(analysis.get("ci_lower_limit"))
    ci_upper = _str(analysis.get("ci_upper_limit"))
    groups_description = _str(analysis.get("groups_description"))
    group_titles = [_str(g) for g in analysis.get("group_titles", []) if _str(g)]
    non_inferiority_type = _str(analysis.get("non_inferiority_type"))
    non_inferiority_description = _str(analysis.get("non_inferiority_description"))
    estimate_description = _str(analysis.get("estimate_description"))
    other_analysis_description = _str(analysis.get("other_analysis_description"))

    if method:
        details.append(f"method: {method}")
    if param_type and param_value:
        details.append(f"{param_type}: {param_value}")
    elif param_value:
        details.append(f"estimate: {param_value}")
    if dispersion_type and dispersion_value:
        details.append(f"{dispersion_type}: {dispersion_value}")
    if p_value:
        p_text = f"p={p_modifier}{p_value}" if p_modifier else f"p={p_value}"
        details.append(p_text)
    if ci_lower and ci_upper:
        ci_label = f"{ci_percent}% CI" if ci_percent else "CI"
        details.append(f"{ci_label}: {ci_lower} to {ci_upper}")
    if estimate_description:
        details.append(estimate_description)
    if other_analysis_description:
        details.append(other_analysis_description)
    if non_inferiority_type:
        non_inferiority = f"non-inferiority: {non_inferiority_type}"
        if non_inferiority_description:
            non_inferiority += f" ({non_inferiority_description})"
        details.append(non_inferiority)
    if groups_description:
        details.append(f"groups: {groups_description}")
    elif group_titles:
        details.append(f"groups: {_join(group_titles)}")

    if not details:
        return None

    label = f"- {title}" if title else "- Analysis"
    return f"{label}: " + "; ".join(details)


def render_results_and_safety(trial_data: Dict[str, Any]) -> Optional[str]:
    """
    Returns None when has_results is False or when all results data is empty.
    Otherwise renders participant flow, primary outcome results, capped secondary
    outcomes, and adverse event summary.  Target ~500-1500 tokens.
    """
    if not trial_data.get("has_results"):
        return None

    participant_flow = trial_data.get("participant_flow")
    outcome_measures = trial_data.get("outcome_measures") or []
    reported_events = trial_data.get("reported_events") or []

    # Return None when there's nothing real to render
    if not participant_flow and not outcome_measures and not reported_events:
        return None

    nct_id = _str(trial_data.get("nct_id")) or "this trial"
    overall_status = _str(trial_data.get("overall_status")) or ""
    submitted_date = _str(trial_data.get("results_first_submitted_date")) or "not specified"

    parts: List[str] = []

    # ── Header ──────────────────────────────────────────────────────────────
    header = f"Results — {nct_id}"
    if overall_status:
        header += f" ({overall_status})"
    parts.append(header)
    parts.append(f"Results first submitted: {submitted_date}")
    parts.append("")

    # ── Participant flow ─────────────────────────────────────────────────────
    if participant_flow:
        flow_lines: List[str] = ["Participant Flow"]
        recruitment = _str(participant_flow.get("recruitment_details"))
        if recruitment:
            flow_lines.append(f"Recruitment: {recruitment}")
        pre_assignment = _str(participant_flow.get("pre_assignment_details"))
        if pre_assignment:
            flow_lines.append(f"Pre-assignment: {pre_assignment}")
        if len(flow_lines) > 1:
            parts.extend(flow_lines)
            parts.append("")

    # ── Primary outcomes ─────────────────────────────────────────────────────
    primary_outcomes = [o for o in outcome_measures if _str(o.get("outcome_type")) == "Primary"]
    if primary_outcomes:
        parts.append("Primary Outcomes")
        for o in primary_outcomes:
            title = _str(o.get("title")) or "(untitled)"
            time_frame = _str(o.get("time_frame")) or ""
            units = _str(o.get("units")) or ""
            param_type = _str(o.get("param_type")) or ""
            line = f"- {title}"
            if time_frame:
                line += f" (Time frame: {time_frame})"
            parts.append(line)
            if units or param_type:
                detail = []
                if units:
                    detail.append(f"Units: {units}")
                if param_type:
                    detail.append(f"measure: {param_type}")
                parts.append("  " + "; ".join(detail))
            measurements = o.get("measurements") or []
            for m in measurements:
                group_title = _str(m.get("group_title")) or _str(m.get("ctgov_group_code")) or "?"
                param_value = _str(m.get("param_value"))
                if param_value:
                    val_line = f"  {group_title}: {param_value}"
                    if units:
                        val_line += f" {units}"
                    parts.append(val_line)
        parts.append("")

    # ── Secondary outcomes (capped at 5, titles + time frame only) ───────────
    secondary_outcomes = [o for o in outcome_measures if _str(o.get("outcome_type")) == "Secondary"]
    if secondary_outcomes:
        parts.append("Secondary Outcomes")
        for o in secondary_outcomes[:5]:
            title = _str(o.get("title")) or "(untitled)"
            time_frame = _str(o.get("time_frame")) or ""
            line = f"- {title}"
            if time_frame:
                line += f" (Time frame: {time_frame})"
            parts.append(line)
        if len(secondary_outcomes) > 5:
            parts.append(f"  ... and {len(secondary_outcomes) - 5} more secondary outcomes.")
        parts.append("")

    # ── Statistical analyses (capped) ────────────────────────────────────────
    analysis_lines: List[str] = []
    for o in outcome_measures:
        for analysis in o.get("analyses") or []:
            line = _analysis_line(o, analysis)
            if line:
                analysis_lines.append(line)
            if len(analysis_lines) >= 5:
                break
        if len(analysis_lines) >= 5:
            break

    if analysis_lines:
        parts.append("Statistical Analyses")
        parts.extend(analysis_lines)
        total_analyses = sum(len(o.get("analyses") or []) for o in outcome_measures)
        if total_analyses > len(analysis_lines):
            parts.append(f"  ... and {total_analyses - len(analysis_lines)} more analysis rows.")
        parts.append("")

    # ── Adverse events ───────────────────────────────────────────────────────
    if reported_events:
        serious = [e for e in reported_events if (e.get("event_type") or "").lower() == "serious"]
        other = [e for e in reported_events if (e.get("event_type") or "").lower() == "other"]

        if serious:
            parts.append("Serious Adverse Events by Organ System")
            # Sort descending by subjects_affected, cap at 10
            serious_sorted = sorted(
                serious,
                key=lambda e: e.get("subjects_affected") or 0,
                reverse=True,
            )[:10]
            for e in serious_sorted:
                organ = _str(e.get("organ_system")) or "Unknown"
                term = _str(e.get("adverse_event_term")) or ""
                affected = e.get("subjects_affected")
                at_risk = e.get("subjects_at_risk")
                group_title = _str(e.get("group_title")) or ""
                row = f"  {organ}"
                if term:
                    row += f": {term}"
                if affected is not None and at_risk is not None:
                    row += f" — {affected}/{at_risk} subjects"
                elif affected is not None:
                    row += f" — {affected} subjects affected"
                if group_title:
                    row += f" ({group_title})"
                parts.append(row)
            if len(serious) > 10:
                parts.append(f"  ... and {len(serious) - 10} more serious adverse event rows.")
            parts.append("")

        if other:
            parts.append("Other Notable Adverse Events")
            # Filter to events with subjects_affected > 0 or non-zero frequency threshold, cap at 5
            notable = [
                e for e in other
                if (e.get("subjects_affected") or 0) > 0
                or (e.get("frequency_threshold") or 0) > 0
            ]
            notable_sorted = sorted(
                notable,
                key=lambda e: e.get("subjects_affected") or 0,
                reverse=True,
            )[:5]
            for e in notable_sorted:
                organ = _str(e.get("organ_system")) or "Unknown"
                term = _str(e.get("adverse_event_term")) or ""
                affected = e.get("subjects_affected")
                at_risk = e.get("subjects_at_risk")
                group_title = _str(e.get("group_title")) or ""
                row = f"  {organ}"
                if term:
                    row += f": {term}"
                if affected is not None and at_risk is not None:
                    row += f" — {affected}/{at_risk} subjects"
                elif affected is not None:
                    row += f" — {affected} subjects affected"
                if group_title:
                    row += f" ({group_title})"
                parts.append(row)
            if len(notable) > 5:
                parts.append(f"  ... and {len(notable) - 5} more other adverse event rows.")
            parts.append("")

    text = "\n".join(parts).rstrip()

    # Safety cap: ~6000 chars to stay under ~1500 tokens
    if len(text) > 6000:
        text = text[:5950] + "\n\n[Results summary truncated to fit embedding limits]"

    return text


# ---------------------------------------------------------------------------
# 5. Context
# ---------------------------------------------------------------------------

def render_context(trial_data: Dict[str, Any]) -> str:
    """
    Prose covering sponsor, collaborators, countries, status, completion year,
    and secondary identifiers. Target 100-400 tokens.
    """
    parts: List[str] = []

    lead_sponsor = _str(trial_data.get("lead_sponsor"))
    sponsor_class = _str(trial_data.get("sponsor_class"))
    collab_sponsors = [_str(s) for s in trial_data.get("collab_sponsors", []) if _str(s)]
    countries = [_str(c) for c in trial_data.get("countries", []) if _str(c)]
    overall_status = _str(trial_data.get("overall_status"))
    completion_year = trial_data.get("completion_year")
    id_information = trial_data.get("id_information") or []

    # ── Sponsor sentence ────────────────────────────────────────────────────
    if lead_sponsor:
        label = _sponsor_class_label(sponsor_class)
        sponsor_str = f"Sponsored by {lead_sponsor}"
        if label:
            sponsor_str += f" ({label})"
        if collab_sponsors:
            sponsor_str += f" with collaborator{'s' if len(collab_sponsors) > 1 else ''} {_join(collab_sponsors)}"
        parts.append(sponsor_str + ".")
    elif collab_sponsors:
        parts.append(f"Collaborators: {_join(collab_sponsors)}.")

    # ── Countries sentence ──────────────────────────────────────────────────
    if countries:
        count = len(countries)
        if count <= 4:
            parts.append(f"Study conducted in {_join(countries)}.")
        else:
            # Name a representative sample of four to keep the prose readable
            sample = _join(countries[:4])
            parts.append(
                f"Study conducted in {count} countries including {sample}, and others."
            )

    # ── Status and completion ───────────────────────────────────────────────
    if overall_status:
        status_str = f"Status: {overall_status.lower()}"
        if completion_year:
            status_str += f" ({completion_year})"
        parts.append(status_str + ".")

    # ── Secondary identifiers ───────────────────────────────────────────────
    id_phrases: List[str] = []
    ind_phrases: List[str] = []

    for id_info in id_information:
        id_value = _str(id_info.get("id_value"))
        id_type = _str(id_info.get("id_type"))
        id_source = _str(id_info.get("id_source"))
        if not id_value:
            continue

        # Surface IND numbers prominently; they are critical for regulatory context
        if id_type and "ind" in id_type.lower():
            label = f"IND {id_value}"
            if id_source:
                label += f" ({id_source})"
            ind_phrases.append(label)
        else:
            label = id_value
            if id_type and id_source:
                label = f"{id_type} {id_value} ({id_source})"
            elif id_type:
                label = f"{id_type} {id_value}"
            elif id_source:
                label = f"{id_source} {id_value}"
            id_phrases.append(label)

    all_ids = ind_phrases + id_phrases
    if all_ids:
        parts.append("Secondary identifiers: " + "; ".join(all_ids) + ".")

    return " ".join(parts) if parts else ""


# ---------------------------------------------------------------------------
# Module-level aggregator
# ---------------------------------------------------------------------------

def render_all_chunks(trial_data: Dict[str, Any]) -> Dict[str, str]:
    """
    Returns {chunk_type: prose} for all applicable chunk types.
    Omits chunk types where the renderer returns None.
    """
    renderers = {
        "design_rationale": render_design_rationale,
        "endpoints": render_endpoints,
        "eligibility": render_eligibility,
        "results_and_safety": render_results_and_safety,
        "context": render_context,
    }
    result: Dict[str, str] = {}
    for chunk_type, renderer in renderers.items():
        prose = renderer(trial_data)
        if prose is not None and prose.strip():
            result[chunk_type] = prose
    return result
