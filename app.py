"""Application entry point."""
import streamlit as st
from app.ui import session, components
from app.ui.session import KEY_CODE_WIDGET, KEY_TESTS_WIDGET
from app.agents.pipeline import CodeGenerationPipeline
from app.utils.code_executor import CodeExecutor
from app.core.models import PipelineStatus

st.set_page_config(
    page_title="Code Generation Agent",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown("""
<style>
/* ── Base ──────────────────────────────────────────────── */
body, .stApp       { background:#0f1117; color:#e2e8f0; }
footer { visibility:hidden; }
.block-container   { max-width:1180px; padding-top:1.6rem; padding-bottom:3rem; }

/* ── Header ────────────────────────────────────────────── */
.hdr {
    display:flex; align-items:center; gap:1rem;
    background:linear-gradient(135deg,#1e1b4b 0%,#2d1b69 100%);
    border:1px solid #312e81; border-radius:12px;
    padding:1.5rem 1.5rem; margin-bottom:1.5rem;
    margin-top: 3.5rem;
    box-shadow:0 0 40px rgba(99,102,241,.15);
}
.hdr-icon  { font-size:2rem; color:#a5b4fc; line-height:1; }
.hdr-title { font-size:1.35rem; font-weight:700; color:#fff; letter-spacing:-.01em; }
.hdr-sub   { font-size:.8rem; color:#a5b4fc; margin-top:.2rem; }

/* ── Form / textarea ────────────────────────────────────── */
textarea {
    font-family:"JetBrains Mono","Fira Code",monospace !important;
    font-size:.82rem !important;
    background:#1a1a2e !important;
    color:#cdd6f4 !important;
    border:1px solid #2d2d4e !important;
    border-radius:8px !important;
}
textarea:focus { border-color:#6366f1 !important; box-shadow:0 0 0 2px rgba(99,102,241,.2) !important; }

/* ── Button ─────────────────────────────────────────────── */
.stButton > button {
    background:linear-gradient(135deg,#4f46e5,#7c3aed) !important;
    color:#fff !important; border:none !important;
    border-radius:8px !important; font-weight:600 !important;
    font-size:.87rem !important; padding:.5rem 1.3rem !important;
    box-shadow:0 2px 12px rgba(99,102,241,.4) !important;
    transition:all .2s !important;
}
.stButton > button:hover {
    transform:translateY(-1px) !important;
    box-shadow:0 4px 18px rgba(99,102,241,.55) !important;
}

/* ── Log ─────────────────────────────────────────────────── */
.log-wrap {
    background:#0d1117; border:1px solid #1e2533;
    border-radius:10px; padding:1rem 1.2rem; margin-bottom:1rem;
    font-family:"JetBrains Mono",monospace; font-size:.76rem;
    max-height:280px; overflow-y:auto;
    box-shadow:inset 0 2px 8px rgba(0,0,0,.4);
}
.log-line   { display:flex; gap:.7rem; margin:.22rem 0; line-height:1.6; }
.log-num    { color:#374151; flex-shrink:0; min-width:1.4rem; text-align:right; }
.log-tot    { color:#818cf8; }
.log-react  { color:#34d399; }
.log-back   { color:#fbbf24; font-weight:600; }
.log-done   { color:#f8fafc; font-weight:700; }
.log-error  { color:#f87171; }

/* ── Solution plan ──────────────────────────────────────── */
.metric-box   { background:#161b27; border:1px solid #1e2533; border-radius:8px; padding:.6rem .8rem; }
.metric-label { font-size:.68rem; text-transform:uppercase; letter-spacing:.06em; color:#6b7280; margin-bottom:.2rem; }
.metric-value { font-size:.83rem; font-weight:600; color:#e2e8f0; }
.plan-row     { font-size:.82rem; color:#cbd5e1; margin-top:.5rem; line-height:1.6; }

/* ── Tree nodes ─────────────────────────────────────────── */
.tree-level-label {
    font-size:.72rem; font-weight:700; letter-spacing:.07em;
    text-transform:uppercase; margin:.8rem 0 .3rem;
}
.tree-node  {
    background:#161b27; border:1px solid #1e2533;
    border-radius:6px; padding:.5rem .75rem; margin-bottom:.3rem;
}
.node-header {
    display:flex; justify-content:space-between;
    align-items:flex-start; gap:.5rem;
}
.node-score { font-size:.78rem; color:#6b7280; flex-shrink:0; }
.node-badge {
    font-size:.68rem; padding:.1rem .4rem;
    border-radius:99px; font-weight:600;
}
.pruned-badge { background:#1f1f1f; color:#6b7280; }
.score-bar-bg {
    background:#1e2533; border-radius:3px;
    height:3px; margin-top:.35rem;
}
.score-bar-fill { height:3px; border-radius:3px; transition:width .3s; }

/* ── ReAct rows ─────────────────────────────────────────── */
.react-row {
    border-left:3px solid; padding:.35rem .8rem;
    background:#161b27; border-radius:0 5px 5px 0;
    margin-bottom:.35rem; display:flex; align-items:center; gap:.6rem;
}
.react-status { font-size:.78rem; color:#6b7280; }

/* ── Result badge ───────────────────────────────────────── */
.result-bar {
    display:flex; align-items:center; gap:.8rem;
    background:#161b27; border:1px solid #1e2533;
    border-radius:8px; padding:.65rem 1rem; margin-bottom:1rem;
}
.res-badge {
    padding:.2rem .7rem; border-radius:99px;
    font-size:.75rem; font-weight:700; letter-spacing:.04em;
}
.res-pass { background:#064e3b; color:#6ee7b7; }
.res-fail { background:#450a0a; color:#fca5a5; }
.res-algo { font-size:.82rem; color:#94a3b8; }

/* ── Exec result ────────────────────────────────────────── */
.exec-badge { display:flex; align-items:center; gap:.5rem; margin:.3rem 0; }
.exec-dot   { width:8px; height:8px; border-radius:50%; flex-shrink:0; }
.exec-ms    { font-size:.75rem; color:#6b7280; margin-left:.3rem; }

/* ── Section label ──────────────────────────────────────── */
.sec-lbl {
    font-size:.68rem; font-weight:700; letter-spacing:.08em;
    text-transform:uppercase; color:#4b5563; margin-bottom:.4rem;
}

/* ── Expander ───────────────────────────────────────────── */
.streamlit-expanderHeader {
    background:#161b27 !important; border-radius:6px !important;
    font-size:.84rem !important; font-weight:600 !important; color:#e2e8f0 !important;
}
hr { border-color:#1e2533; margin:1.3rem 0; }
</style>
""", unsafe_allow_html=True)

# ── Bootstrap ──────────────────────────────────────────────────────────────────
session.init()
executor = CodeExecutor()
state    = session.get_state()

components.render_header()
feature_text, submitted = components.render_feature_input()

if submitted:
    if not feature_text:
        st.warning("Please describe the feature to implement.")
        st.stop()

    state = session.reset(feature_text)

    st.markdown("**Running pipeline...**")
    log_ph    = st.empty()
    log_lines: list[str] = []
    _step     = [0]

    _CSS = {
        PipelineStatus.TOT:      "log-tot",
        PipelineStatus.REACT:    "log-react",
        PipelineStatus.COMPLETE: "log-done",
        PipelineStatus.ERROR:    "log-error",
    }
    _PFX = {
        PipelineStatus.TOT:      "[ToT]   ",
        PipelineStatus.REACT:    "[ReAct] ",
        PipelineStatus.COMPLETE: "[Done]  ",
        PipelineStatus.ERROR:    "[Error] ",
    }

    def on_progress(status: PipelineStatus, message: str) -> None:
        _step[0] += 1
        css  = _CSS.get(status, "log-tot")
        pfx  = _PFX.get(status, "")
        if "backtrack" in message.lower():
            css = "log-back"
        log_lines.append(
            f'<div class="log-line">'
            f'<span class="log-num">{_step[0]:02d}</span>'
            f'<span class="{css}">{pfx} {message}</span>'
            f'</div>')
        log_ph.markdown(
            '<div class="log-wrap">' + "".join(log_lines) + "</div>",
            unsafe_allow_html=True)

    state.on_progress = on_progress

    try:
        result = CodeGenerationPipeline().run(feature_text, state)
        session.set_code(result.final_code)
        session.set_tests(result.final_tests)
    except Exception as exc:
        state.status = PipelineStatus.ERROR
        state.error  = str(exc)
        on_progress(PipelineStatus.ERROR, str(exc))

    st.rerun()

# ── Results ────────────────────────────────────────────────────────────────────
components.render_pipeline_status(state)

if state.error:
    components.render_error(state.error)
    st.stop()

if state.result:
    passed = state.result.tests_passed
    algo   = (state.result.solution_plan.time_complexity
              if state.result.solution_plan else "")
    st.markdown(
        f'<div class="result-bar">'
        f'<span class="res-badge {"res-pass" if passed else "res-fail"}">'
        f'{"Tests passed" if passed else "Tests failed"}</span>'
        f'<span class="res-algo">{algo}</span>'
        f'</div>',
        unsafe_allow_html=True)

    components.render_solution_plan(state)
    components.render_tree(state)
    components.render_react_iterations(state)

    st.markdown("<hr>", unsafe_allow_html=True)

    col_code, col_tests = st.columns(2, gap="large")

    with col_code:
        st.markdown('<p class="sec-lbl">Implementation</p>', unsafe_allow_html=True)
        code_val = components.render_code_editor(session.get_code(), KEY_CODE_WIDGET)
        if st.button("Run code", key="btn_run"):
            session.set_run_result(executor.run_code(code_val))
        rr = session.get_run_result()
        if rr:
            components.render_execution_result(rr, "Execution")

    with col_tests:
        st.markdown('<p class="sec-lbl">Unit tests</p>', unsafe_allow_html=True)
        tests_val = components.render_code_editor(session.get_tests(), KEY_TESTS_WIDGET)
        if st.button("Run tests", key="btn_tests"):
            session.set_test_result(executor.run_tests(code_val, tests_val))
        tr = session.get_test_result()
        if tr:
            components.render_execution_result(tr, "Tests")
