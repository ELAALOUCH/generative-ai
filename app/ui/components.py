import streamlit as st
from app.core.models import (
    ExecutionResult, ExecutionStatus,
    NodeLevel, NodeStatus,
    PipelineState, PipelineStatus,
)

_LEVEL_LABELS = {
    NodeLevel.PROBLEM:    "L1 — Problem type",
    NodeLevel.ALGORITHM:  "L2 — Algorithm",
    NodeLevel.STRUCTURES: "L3 — Data structures",
}
_LEVEL_COLORS = {
    NodeLevel.PROBLEM:    "#6366f1",
    NodeLevel.ALGORITHM:  "#8b5cf6",
    NodeLevel.STRUCTURES: "#06b6d4",
}


def render_header() -> None:
    st.markdown("""
    <div class="hdr">
        <div class="hdr-icon">◈</div>
        <div>
            <div class="hdr-title">Code Generation Agent</div>
            <div class="hdr-sub">
                Tree of Thoughts exploration · ReAct execution · Backtracking on failure
            </div>
        </div>
    </div>""", unsafe_allow_html=True)


def render_feature_input() -> tuple[str, bool]:
    with st.form("ff", clear_on_submit=False):
        text = st.text_area(
            "Feature",
            placeholder="Describe the Python feature or algorithm you want to implement...",
            height=100,
            label_visibility="collapsed",
        )
        col1, col2 = st.columns([5, 1])
        with col1:
            st.caption("The agent will explore the problem, select the optimal algorithm, "
                       "write the code, and run the tests automatically.")
        with col2:
            submitted = st.form_submit_button("Generate", use_container_width=True)
    return text.strip(), submitted


def render_pipeline_status(state: PipelineState) -> None:
    if state.status == PipelineStatus.PENDING:
        return
    labels = {
        PipelineStatus.TOT:      ("complete", "Stage 1 — Tree of Thoughts"),
        PipelineStatus.REACT:    ("complete", "Stage 2 — ReAct"),
        PipelineStatus.COMPLETE: ("complete", "Complete"),
        PipelineStatus.ERROR:    ("error",    "Failed"),
    }
    ui_state, label = labels.get(state.status, ("complete", state.current_step))
    st.status(label, state=ui_state, expanded=False)


def render_solution_plan(state: PipelineState) -> None:
    if not state.solution_plan:
        return
    p = state.solution_plan
    with st.expander("Solution plan", expanded=True):
        cols = st.columns(4)
        _metric(cols[0], "Problem type",   p.problem_type[:60])
        _metric(cols[1], "Algorithm",      p.optimal_algorithm[:60])
        _metric(cols[2], "Time",           p.time_complexity)
        _metric(cols[3], "Space",          p.space_complexity)
        st.markdown(
            f"<div class='plan-row'><b>Data structures:</b> {p.data_structures}</div>",
            unsafe_allow_html=True)
        st.markdown(
            f"<div class='plan-row'><b>Edge cases:</b> {p.edge_cases[:200]}</div>",
            unsafe_allow_html=True)


def render_tree(state: PipelineState) -> None:
    if not state.tree_nodes:
        return
    with st.expander("Tree of Thoughts — exploration trace", expanded=False):
        for level in [NodeLevel.PROBLEM, NodeLevel.ALGORITHM, NodeLevel.STRUCTURES]:
            nodes = [n for n in state.tree_nodes if n.level == level]
            if not nodes:
                continue
            color = _LEVEL_COLORS.get(level, "#94a3b8")
            label = _LEVEL_LABELS.get(level, "")
            st.markdown(
                f"<div class='tree-level-label' style='color:{color}'>{label}</div>",
                unsafe_allow_html=True)

            for n in sorted(nodes, key=lambda x: x.score, reverse=True):
                _render_tree_node(n, color)


def render_react_iterations(state: PipelineState) -> None:
    if not state.react_iterations:
        return
    total  = len(state.react_iterations)
        
    with st.expander(f"ReAct loop — {total} iteration(s)", expanded=False):
        for it in state.react_iterations:
            ok    = it.tests_passed
            color = "#10b981" if ok else "#ef4444"
            icon  = "✓" if ok else "✗"
            st.markdown(f"""
            <div class='react-row' style='border-left-color:{color}'>
                <span style='color:{color};font-weight:700'>{icon} Iteration {it.index}</span>
                <span class='react-status'>{'passed' if ok else 'failed'}</span>
            </div>""", unsafe_allow_html=True)
            if it.test_stdout and not ok:
                st.code(it.test_stdout[:400], language="text")


def render_code_editor(initial_value: str, widget_key: str) -> str:
    return st.text_area(
        "Code editor",
        value=initial_value,
        height=380,
        key=widget_key,
        label_visibility="collapsed",
    )


def render_execution_result(result: ExecutionResult, label: str) -> None:
    color = {"success": "#10b981", "failure": "#ef4444"}.get(
        result.status.value, "#f59e0b")
    word  = {"success": "passed", "failure": "failed"}.get(
        result.status.value, "error")
    st.markdown(
        f"<div class='exec-badge'>"
        f"<span class='exec-dot' style='background:{color}'></span>"
        f"<span style='color:{color};font-weight:600'>{label}: {word}</span>"
        f"<span class='exec-ms'>{result.duration_ms} ms</span>"
        f"</div>",
        unsafe_allow_html=True)
    if result.stdout:
        st.code(result.stdout, language="text")
    if result.stderr:
        with st.expander("Errors", expanded=(result.status != ExecutionStatus.SUCCESS)):
            st.code(result.stderr, language="text")


def render_error(message: str) -> None:
    st.error(message)


# ── private helpers ───────────────────────────────────────────────────────────

def _render_tree_node(node, color: str) -> None:
    is_selected = node.status == NodeStatus.SELECTED
    is_pruned   = node.status == NodeStatus.PRUNED
    bar_w       = int(node.score * 100)
    bar_color   = "#10b981" if is_selected else ("#94a3b8" if is_pruned else color)
    opacity     = "0.4" if is_pruned else "1"
    strike      = "text-decoration:line-through;" if is_pruned else ""
    badge       = ""
    if is_selected:
        badge = f"<span class='node-badge' style='background:{color}20;color:{color}'>selected</span>"
    elif is_pruned:
        badge = "<span class='node-badge pruned-badge'>pruned</span>"

    st.markdown(f"""
    <div class='tree-node' style='opacity:{opacity}'>
        <div class='node-header'>
            <span style='font-size:.82rem;{strike}'>{node.thought[:100]}
            {'...' if len(node.thought)>100 else ''}</span>
            <div style='display:flex;align-items:center;gap:.4rem;flex-shrink:0'>
                {badge}
                <span class='node-score'>{node.score:.2f}</span>
            </div>
        </div>
        <div class='score-bar-bg'>
            <div class='score-bar-fill' style='width:{bar_w}%;background:{bar_color}'></div>
        </div>
    </div>""", unsafe_allow_html=True)


def _metric(col, label: str, value: str) -> None:
    col.markdown(
        f"<div class='metric-box'>"
        f"<div class='metric-label'>{label}</div>"
        f"<div class='metric-value'>{value}</div>"
        f"</div>",
        unsafe_allow_html=True)
