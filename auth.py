import hmac

import streamlit as st


def _configured_password():
    try:
        password = st.secrets["APP_PASSWORD"]
    except Exception:
        return None
    if not isinstance(password, str) or password == "":
        return None
    return password


def _passwords_match(entered, expected):
    if not isinstance(entered, str):
        return False
    return hmac.compare_digest(entered.encode("utf-8"), expected.encode("utf-8"))


def require_authentication():
    """秘密情報を使う画面の前で認証を要求する。未認証ならここで停止する。"""
    if st.session_state.get("authenticated") is True:
        return

    st.markdown("### ログインが必要です")
    st.write("このアプリは共有のAPIキーを使うため、認証済みの利用者だけが操作できます。")

    expected = _configured_password()
    if expected is None:
        st.error("APP_PASSWORD が secrets に設定されていないため、アプリを利用できません。")
        st.stop()

    with st.form("login_form"):
        entered = st.text_input("パスワード", type="password")
        submitted = st.form_submit_button("ログイン")

    if submitted:
        if _passwords_match(entered, expected):
            st.session_state["authenticated"] = True
            st.rerun()
        st.error("パスワードが正しくありません。")

    st.stop()


def render_logout_button():
    if st.session_state.get("authenticated") is True:
        if st.sidebar.button("ログアウト", key="auth_logout"):
            st.session_state["authenticated"] = False
            st.rerun()
