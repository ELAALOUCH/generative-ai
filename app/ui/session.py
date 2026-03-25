import streamlit as st
from app.core.models import PipelineState, PipelineStatus

_S  = "pipeline_state"
_C  = "code_store"
_T  = "tests_store"
_RR = "run_result"
_TR = "test_result"

KEY_CODE_WIDGET  = "widget_code"
KEY_TESTS_WIDGET = "widget_tests"


def init() -> None:
    for k, v in {_S: PipelineState(), _C: "", _T: "",
                 _RR: None, _TR: None}.items():
        if k not in st.session_state:
            st.session_state[k] = v


def get_state() -> PipelineState:
    return st.session_state[_S]


def reset(feature: str) -> PipelineState:
    st.session_state[_S]  = PipelineState(status=PipelineStatus.PENDING)
    st.session_state[_C]  = ""
    st.session_state[_T]  = ""
    st.session_state[_RR] = None
    st.session_state[_TR] = None
    st.session_state.pop(KEY_CODE_WIDGET,  None)
    st.session_state.pop(KEY_TESTS_WIDGET, None)
    return st.session_state[_S]


def set_code(v):        st.session_state[_C]  = v
def set_tests(v):       st.session_state[_T]  = v
def set_run_result(v):  st.session_state[_RR] = v
def set_test_result(v): st.session_state[_TR] = v

def get_code():
    return st.session_state.get(KEY_CODE_WIDGET,
                                st.session_state.get(_C, ""))
def get_tests():
    return st.session_state.get(KEY_TESTS_WIDGET,
                                st.session_state.get(_T, ""))
def get_run_result():  return st.session_state.get(_RR)
def get_test_result(): return st.session_state.get(_TR)
