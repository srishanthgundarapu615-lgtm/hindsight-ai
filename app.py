
from datetime import date

import streamlit as st
from auth import (
    AuthenticationError,
    authenticate_user,
    get_user_profile,
    register_user,
    update_user_profile,
)
from ai_engine import stream_answer
from database import (
    DatabaseError,
    initialize_auth_database,
)
from followups import (
    create_follow_up,
    delete_follow_up,
    list_follow_ups,
    set_follow_up_completed,
)
from memory import (
    MemoryStoreError,
    count_messages,
    delete_conversation,
    load_recent_messages,
    new_conversation_id,
    save_message,
)

st.set_page_config(
    page_title="Hindsight AI",
    page_icon="✦",
    layout="wide",
    initial_sidebar_state="expanded"
)

# ---------------- SESSION STATE ----------------

if "history" not in st.session_state:
    st.session_state.history = []

if "customer" not in st.session_state:
    st.session_state.customer = "Alex Morgan"

if "page" not in st.session_state:
    st.session_state.page = "Overview"

if "conversation_id" not in st.session_state:
    st.session_state.conversation_id = new_conversation_id()

if "authenticated_user" not in st.session_state:
    st.session_state.authenticated_user = None

if "account_profile" not in st.session_state:
    st.session_state.account_profile = None

DATABASE_SCHEMA_VERSION = 2


def start_new_conversation():
    st.session_state.history = []
    st.session_state.conversation_id = new_conversation_id()
    st.session_state.page = "AI Conversations"


def clear_conversation():
    delete_conversation(
        st.session_state.customer,
        st.session_state.conversation_id,
        owner=st.session_state.authenticated_user
    )
    st.session_state.history = []
    st.session_state.conversation_id = new_conversation_id()
    st.session_state.conversation_cleared = True


def logout():
    st.session_state.authenticated_user = None
    st.session_state.account_profile = None
    st.session_state.history = []
    st.session_state.conversation_id = new_conversation_id()
    st.session_state.page = "Overview"


def begin_authenticated_session(identifier, profile):
    st.session_state.authenticated_user = identifier
    st.session_state.account_profile = profile
    st.session_state.history = []
    st.session_state.customer = "Alex Morgan"
    st.session_state.conversation_id = new_conversation_id()
    st.session_state.page = "Overview"


def render_login_scene():
    st.markdown(
        """
        <div class="login-scene" aria-hidden="true">
            <div class="login-scene-grid"></div>
            <div class="login-scene-sphere login-scene-sphere-one"></div>
            <div class="login-scene-sphere login-scene-sphere-two"></div>
            <div class="login-scene-orbit login-scene-orbit-one"></div>
            <div class="login-scene-orbit login-scene-orbit-two"></div>
            <div class="login-scene-robot">
                <div class="login-scene-robot-antenna"><span></span></div>
                <div class="login-scene-robot-head">
                    <div class="login-scene-robot-face">
                        <span class="login-scene-robot-eye"></span>
                        <span class="login-scene-robot-eye"></span>
                        <span class="login-scene-robot-mouth"></span>
                    </div>
                </div>
                <div class="login-scene-robot-neck"></div>
                <div class="login-scene-robot-body">
                    <span class="login-scene-robot-core">✦</span>
                    <span class="login-scene-robot-light"></span>
                </div>
                <div class="login-scene-robot-arm login-scene-robot-arm-left"></div>
                <div class="login-scene-robot-arm login-scene-robot-arm-right"></div>
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )


def render_profile_setup():
    render_login_scene()
    left, center, right = st.columns([0.7, 2.4, 0.7])

    with center:
        st.markdown(
            """
            <div class="login-hero">
                <div class="login-orb" aria-hidden="true">
                    <span class="login-orb-core">✦</span>
                    <span class="login-orbit-ring login-orbit-ring-one"></span>
                    <span class="login-orbit-ring login-orbit-ring-two"></span>
                    <span class="login-orb-spark">✦</span>
                </div>
                <div class="brand">✦ Hindsight AI</div>
                <div class="brand-sub">PERSONALIZE YOUR WORKSPACE</div>
                <h1>Tell us how to help.</h1>
                <p>Add your name and the topic you want Hindsight AI to focus on.</p>
            </div>
            """,
            unsafe_allow_html=True
        )

        with st.container(border=True, key="profile-setup-card"):
            with st.form("complete_profile_form"):
                display_name = st.text_input(
                    "Your name",
                    placeholder="Enter your name",
                    max_chars=80
                )
                topic_context = st.text_area(
                    "Your interests and goals",
                    placeholder=(
                        "Add topics you care about, goals, or ways you want "
                        "your AI assistant to help."
                    ),
                    max_chars=1500,
                    height=110
                )
                submitted = st.form_submit_button(
                    "Continue",
                    use_container_width=True
                )

            if submitted:
                try:
                    profile = update_user_profile(
                        st.session_state.authenticated_user,
                        display_name,
                        topic_context
                    )
                except (AuthenticationError, DatabaseError) as error:
                    st.error(str(error))
                else:
                    st.session_state.account_profile = profile
                    st.rerun()


def render_login_page(database_ready, database_error):
    render_login_scene()
    left, center, right = st.columns([0.7, 2.4, 0.7])

    with center:
        st.markdown(
            """
            <div class="login-hero">
                <div class="login-orb" aria-hidden="true">
                    <span class="login-orb-core">✦</span>
                    <span class="login-orbit-ring login-orbit-ring-one"></span>
                    <span class="login-orbit-ring login-orbit-ring-two"></span>
                    <span class="login-orb-spark">✦</span>
                </div>
                <div class="brand">✦ Hindsight AI</div>
                <div class="brand-sub">INTELLIGENT SUPPORT PLATFORM</div>
                <h1>Your support workspace, secured.</h1>
                <p>Sign in or create an account to continue.</p>
            </div>
            """,
            unsafe_allow_html=True
        )

        with st.container(border=True, key="login-card"):
            if not database_ready:
                st.error(
                    database_error
                    or "Local account storage is unavailable. Restart the app and try again."
                )

            sign_in_tab, register_tab = st.tabs(["Sign in", "Create account"])

            with sign_in_tab:
                with st.form("sign_in_form"):
                    login_identifier = st.text_input(
                        "Phone number or email",
                        placeholder="Enter your phone number or email"
                    )
                    login_password = st.text_input(
                        "Password",
                        type="password",
                        placeholder="Enter your password"
                    )
                    sign_in = st.form_submit_button(
                        "Sign in",
                        use_container_width=True,
                        disabled=not database_ready
                    )

                if sign_in and database_ready:
                    try:
                        identifier = authenticate_user(
                            login_identifier,
                            login_password
                        )
                        profile = (
                            get_user_profile(identifier) if identifier else None
                        )
                    except (AuthenticationError, DatabaseError) as error:
                        st.error(str(error))
                    else:
                        if identifier:
                            begin_authenticated_session(identifier, profile)
                            st.rerun()
                        else:
                            st.error("Email/phone or password is incorrect.")

            with register_tab:
                with st.form("register_form"):
                    register_name = st.text_input(
                        "Your name",
                        placeholder="Enter your name",
                        max_chars=80
                    )
                    register_identifier = st.text_input(
                        "Phone number or email",
                        placeholder="Enter your phone number or email"
                    )
                    topic_context = st.text_area(
                        "Your interests and goals",
                        placeholder=(
                            "Add topics you care about, goals, or ways you want "
                            "your AI assistant to help."
                        ),
                        max_chars=1500,
                        height=110
                    )
                    register_password = st.text_input(
                        "Password",
                        type="password",
                        placeholder="Create a password (at least 10 characters)"
                    )
                    confirm_password = st.text_input(
                        "Confirm password",
                        type="password",
                        placeholder="Re-enter your password"
                    )
                    register = st.form_submit_button(
                        "Create account",
                        use_container_width=True,
                        disabled=not database_ready
                    )

                if register and database_ready:
                    if not register_name.strip():
                        st.error("Enter your name to create an account.")
                    elif not topic_context.strip():
                        st.error(
                            "Add at least one interest, goal, or support topic."
                        )
                    elif register_password != confirm_password:
                        st.error("The passwords do not match.")
                    else:
                        try:
                            identifier = register_user(
                                register_identifier,
                                register_password,
                                register_name,
                                topic_context
                            )
                        except (AuthenticationError, DatabaseError) as error:
                            st.error(str(error))
                        else:
                            profile = {
                                "display_name": register_name.strip(),
                                "topic_context": topic_context.strip(),
                            }
                            begin_authenticated_session(identifier, profile)
                            st.rerun()


# ---------------- 3D DESIGN SYSTEM ----------------

st.markdown("""
<style>

@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800;900&display=swap');

:root {
    --purple: #7662E8;
    --background: #F6F5FC;
    --text: #25233D;
}

* {
    font-family: 'Inter', sans-serif;
}

.stApp {
    background:
        radial-gradient(circle at 80% 10%, #E8E1FF 0%, transparent 28%),
        radial-gradient(circle at 10% 80%, #E7EFFF 0%, transparent 30%),
        #F8F7FC;
    color: var(--text);
}

/* SIDEBAR */

[data-testid="stSidebar"] {
    background: rgba(255,255,255,.95);
    border-right: 1px solid #EAE7F5;
}

.brand {
    font-size: 27px;
    font-weight: 900;
    letter-spacing: -1.5px;
    background: linear-gradient(120deg,#7056DF,#B19AFF);
    -webkit-background-clip: text;
    color: transparent;
    padding-top: 15px;
}

.brand-sub {
    font-size: 12px;
    letter-spacing: 2.5px;
    color: #9692AA;
    margin-bottom: 35px;
}

/* ANIMATIONS */

@keyframes float {
    0%,100% { transform: translateY(0px); }
    50% { transform: translateY(-10px); }
}

@keyframes glow {
    0%,100% {
        box-shadow: 0 8px 25px rgba(116,91,226,.13);
    }
    50% {
        box-shadow: 0 12px 38px rgba(116,91,226,.30);
    }
}

@keyframes appear {
    from {
        opacity: 0;
        transform: translateY(18px) scale(.98);
    }
    to {
        opacity: 1;
        transform: translateY(0) scale(1);
    }
}

@keyframes pulse {
    0%,100% { opacity: 1; }
    50% { opacity: .3; }
}

@keyframes gradientMove {
    0% { background-position: 0% 50%; }
    50% { background-position: 100% 50%; }
    100% { background-position: 0% 50%; }
}

/* HERO */

.hero {
    padding: 38px;
    border-radius: 25px;
    color: white;
    background: linear-gradient(
        120deg,#6651D8,#9075F2,#B19AFF,#705AE1
    );
    background-size: 250% 250%;
    animation: gradientMove 10s ease infinite, glow 5s infinite;
    margin-bottom: 30px;
    box-shadow: 0 18px 40px rgba(105,81,216,.22);
}

.hero h1 {
    color: white;
    font-size: 40px;
    font-weight: 900;
}

.hero p {
    color: #F0ECFF;
    font-size: 16px;
}

.eyebrow {
    color: #E6DEFF;
    font-size: 12px;
    letter-spacing: 3px;
    font-weight: 800;
}

/* STAT CARDS */

.stat-card {
    background: linear-gradient(145deg,#FFFFFF,#F4F0FF);
    border: 1px solid white;
    padding: 24px;
    border-radius: 21px;
    box-shadow:
        0 5px 10px rgba(62,45,120,.04),
        0 15px 30px rgba(62,45,120,.08),
        inset 0 1px 2px white;
    transition: all .35s ease;
    animation: appear .6s ease both;
    min-height: 130px;
}

.stat-card:hover {
    transform: perspective(800px) rotateX(4deg)
               rotateY(-4deg) translateY(-9px);
    box-shadow: 0 22px 42px rgba(105,81,216,.18);
}

.stat-icon {
    font-size: 28px;
    animation: float 4s infinite;
}

.stat-title {
    font-size: 13px;
    font-weight: 700;
    color: #9892AD;
    letter-spacing: 1px;
    margin-top: 12px;
}

.stat-value {
    font-size: 28px;
    font-weight: 900;
    color: #30294E;
    margin-top: 5px;
}

/* GLASS PANELS */

.glass-panel {
    background: rgba(255,255,255,.78);
    backdrop-filter: blur(18px);
    border: 1px solid white;
    border-radius: 23px;
    padding: 25px;
    box-shadow:
        0 12px 35px rgba(53,43,100,.06),
        inset 0 1px 2px white;
    transition: .3s ease;
    animation: appear .6s ease both;
}

.glass-panel:hover {
    transform: translateY(-4px);
    box-shadow: 0 20px 40px rgba(90,70,170,.12);
}

/* CHAT HEADER */

.chat-header {
    padding: 27px;
    border-radius: 22px;
    color: white;
    background: linear-gradient(120deg,#6651D8,#A08AF4);
    box-shadow: 0 15px 35px rgba(105,81,216,.20);
    margin-bottom: 20px;
}

.chat-header h2 {
    color: white;
    font-size: 36px;
    font-weight: 800;
}

.chat-header p {
    color: #F0EBFF;
    font-size: 16px;
}

/* FLOATING AI AVATAR */

.ai-orb {
    width: 75px;
    height: 75px;
    border-radius: 50%;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 34px;
    color: white;
    background: radial-gradient(
        circle at 30% 25%,
        #E7DFFF,
        #A58AF5 35%,
        #6545D8 75%
    );
    box-shadow:
        0 10px 25px rgba(101,69,216,.3),
        inset 0 4px 9px rgba(255,255,255,.6);
    animation: float 3s infinite, glow 3s infinite;
}

.ai-orb-wrap {
    display: flex;
    align-items: center;
    gap: 15px;
    margin-bottom: 20px;
    padding: 10px;
}

.ai-orb-label {
    font-size: 15px;
    color: #7662E8;
    font-weight: 800;
    letter-spacing: 1px;
}

.online-dot {
    display: inline-block;
    width: 9px;
    height: 9px;
    background: #32C98A;
    border-radius: 50%;
    margin-right: 8px;
    box-shadow: 0 0 12px #32C98A;
    animation: pulse 1.8s infinite;
}

/* CHAT MESSAGES */

.stChatMessage {
    background: rgba(255,255,255,.9);
    border: 1px solid #EDE8FA;
    border-radius: 18px;
    padding: 13px;
    box-shadow: 0 6px 18px rgba(50,40,100,.05);
    animation: appear .4s ease both;
}

/* CHAT INPUT */

[data-testid="stChatInput"] {
    background: white;
    border: 1px solid #DED7F8;
    border-radius: 17px;
    box-shadow: 0 8px 25px rgba(90,70,170,.09);
}

[data-testid="stChatInput"]:focus-within {
    border-color: #8A75ED;
    box-shadow: 0 0 0 3px rgba(138,117,237,.12);
}

/* BUTTONS */

.stButton button {
    border-radius: 12px;
    border: 1px solid #E7E1F8;
    background: white;
    color: #6856C8;
    font-weight: 700;
    transition: all .3s ease;
}

.stButton button:hover {
    transform: translateY(-3px);
    background: #F0ECFF;
    border-color: #9B87F0;
    box-shadow: 0 8px 20px rgba(105,81,216,.13);
}

#MainMenu, footer {
    visibility: hidden;
}

.block-container {
    padding-top: 2rem;
    padding-bottom: 3rem;
    font-size: 17px;
}

@media (prefers-reduced-motion: reduce) {
    *, *::before, *::after {
        animation: none !important;
        transition: none !important;
    }
}

</style>
""", unsafe_allow_html=True)

st.markdown("""
<style>
.login-hero {
    text-align: center;
    padding: 18px 10px 20px;
    perspective: 1100px;
}
[data-testid="stMainBlockContainer"]:has(.login-scene) {
    position: relative;
    isolation: isolate;
}
.login-scene {
    position: fixed;
    z-index: -1;
    inset: 0;
    overflow: hidden;
    pointer-events: none;
    perspective: 1400px;
}
.login-scene-grid {
    position: absolute;
    inset: 48% -20% -44%;
    opacity: .14;
    background-image:
        linear-gradient(rgba(118,98,232,.4) 1px, transparent 1px),
        linear-gradient(90deg, rgba(118,98,232,.4) 1px, transparent 1px);
    background-size: 58px 58px;
    transform: perspective(900px) rotateX(66deg);
    transform-origin: top center;
    mask-image: linear-gradient(to bottom, transparent, black 24%, transparent 92%);
    animation: loginGridDrift 18s linear infinite;
}
.login-scene-sphere {
    position: absolute;
    border: 1px solid rgba(255,255,255,.62);
    border-radius: 50%;
    transform-style: preserve-3d;
    filter: drop-shadow(0 35px 75px rgba(87,67,180,.2));
}
.login-scene-sphere-one {
    width: clamp(340px, 48vw, 720px);
    aspect-ratio: 1;
    top: -25vh;
    right: -12vw;
    opacity: .62;
    background:
        radial-gradient(ellipse at 30% 28%, rgba(255,255,255,.9), transparent 16%),
        radial-gradient(circle at 34% 30%, rgba(210,197,255,.88), rgba(151,128,242,.32) 42%, rgba(118,98,232,.04) 72%, transparent 73%);
    box-shadow: inset -35px -30px 90px rgba(106,82,215,.12), inset 18px 15px 48px rgba(255,255,255,.45);
    animation: loginSphereDrift 18s ease-in-out infinite;
}
.login-scene-sphere-two {
    width: clamp(260px, 37vw, 560px);
    aspect-ratio: 1;
    left: -11vw;
    bottom: -31vh;
    opacity: .5;
    background:
        radial-gradient(ellipse at 34% 26%, rgba(255,255,255,.86), transparent 17%),
        radial-gradient(circle at 38% 34%, rgba(205,226,255,.78), rgba(137,160,239,.28) 46%, rgba(118,98,232,.04) 73%, transparent 74%);
    box-shadow: inset -28px -24px 75px rgba(83,111,203,.13), inset 14px 12px 40px rgba(255,255,255,.4);
    animation: loginSphereDrift 22s ease-in-out infinite reverse;
}
.login-scene-orbit {
    position: absolute;
    width: 72vw;
    height: 28vw;
    min-height: 220px;
    border: 1px solid rgba(118,98,232,.19);
    border-radius: 50%;
    transform-style: preserve-3d;
}
.login-scene-orbit-one {
    top: 4%;
    right: -20%;
    transform: rotateX(68deg) rotateY(-14deg);
    animation: loginOrbit3D 32s linear infinite;
}
.login-scene-orbit-two {
    left: -24%;
    bottom: 1%;
    border-style: dashed;
    border-color: rgba(130,159,238,.22);
    transform: rotateY(68deg) rotateX(18deg);
    animation: loginOrbitReverse3D 38s linear infinite;
}
.login-scene-robot {
    position: absolute;
    top: 15%;
    right: 7%;
    width: 250px;
    height: 360px;
    opacity: .31;
    transform-style: preserve-3d;
    filter: drop-shadow(0 28px 42px rgba(89,66,182,.24));
    animation: loginRobotFloat 8s ease-in-out infinite;
}
.login-scene-robot-antenna {
    position: absolute;
    top: 0;
    left: 50%;
    width: 4px;
    height: 38px;
    border-radius: 4px;
    background: linear-gradient(#A58AF5, rgba(118,98,232,.4));
}
.login-scene-robot-antenna span {
    position: absolute;
    top: -9px;
    left: -6px;
    width: 16px;
    height: 16px;
    border: 1px solid rgba(255,255,255,.9);
    border-radius: 50%;
    background: radial-gradient(circle at 30% 25%, #FFF, #B8A7FF 58%, #765FE0);
    box-shadow: 0 0 20px rgba(129,103,238,.8);
    animation: loginRobotPulse 2.4s ease-in-out infinite;
}
.login-scene-robot-head {
    position: absolute;
    top: 28px;
    left: 39px;
    width: 172px;
    height: 132px;
    padding: 12px;
    border: 1px solid rgba(255,255,255,.92);
    border-radius: 48% 48% 40% 40%;
    background: linear-gradient(145deg, rgba(255,255,255,.96), rgba(193,178,255,.9) 42%, rgba(125,103,224,.9));
    box-shadow: inset 12px 10px 24px rgba(255,255,255,.72), inset -10px -12px 24px rgba(91,67,191,.2), 0 16px 35px rgba(87,66,177,.2);
    transform: translateZ(32px) rotateY(-8deg);
}
.login-scene-robot-face {
    position: relative;
    width: 100%;
    height: 100%;
    border: 1px solid rgba(255,255,255,.64);
    border-radius: 44% 44% 38% 38%;
    background: linear-gradient(145deg, rgba(70,57,139,.86), rgba(45,41,98,.94));
    box-shadow: inset 0 5px 16px rgba(28,24,75,.38);
}
.login-scene-robot-eye {
    position: absolute;
    top: 39%;
    left: 25%;
    width: 17px;
    height: 17px;
    border-radius: 50%;
    background: radial-gradient(circle at 32% 28%, #FFF, #B9F5FF 28%, #72DAFF 62%, #8C79FF);
    box-shadow: 0 0 18px rgba(111,221,255,.95);
    animation: loginRobotBlink 5s ease-in-out infinite;
}
.login-scene-robot-eye + .login-scene-robot-eye {
    left: auto;
    right: 25%;
    animation-delay: .12s;
}
.login-scene-robot-mouth {
    position: absolute;
    left: 41%;
    bottom: 21%;
    width: 18%;
    height: 3px;
    border-radius: 4px;
    background: rgba(165,222,255,.88);
    box-shadow: 0 0 12px rgba(111,221,255,.72);
}
.login-scene-robot-neck {
    position: absolute;
    top: 151px;
    left: 105px;
    width: 42px;
    height: 30px;
    border-radius: 10px;
    background: linear-gradient(90deg, rgba(104,82,206,.82), rgba(224,215,255,.94), rgba(104,82,206,.82));
    transform: translateZ(16px);
}
.login-scene-robot-body {
    position: absolute;
    top: 174px;
    left: 31px;
    display: flex;
    width: 188px;
    height: 165px;
    align-items: center;
    justify-content: center;
    border: 1px solid rgba(255,255,255,.86);
    border-radius: 49px 49px 38px 38px;
    background: linear-gradient(145deg, rgba(255,255,255,.95), rgba(187,170,255,.88) 45%, rgba(110,88,213,.92));
    box-shadow: inset 12px 10px 26px rgba(255,255,255,.66), inset -12px -14px 28px rgba(83,61,181,.24), 0 20px 34px rgba(84,63,176,.2);
    transform: translateZ(20px) rotateY(5deg);
}
.login-scene-robot-core {
    display: grid;
    width: 64px;
    height: 64px;
    place-items: center;
    border: 1px solid rgba(255,255,255,.9);
    border-radius: 50%;
    color: white;
    font-size: 30px;
    background: radial-gradient(circle at 30% 25%, #E8FFFF, #8BDBFF 32%, #7662E8 75%);
    box-shadow: 0 0 30px rgba(112,201,255,.72), inset 0 4px 12px rgba(255,255,255,.8);
    animation: loginRobotPulse 3s ease-in-out infinite;
}
.login-scene-robot-light {
    position: absolute;
    right: 23px;
    bottom: 25px;
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: #A8F5E0;
    box-shadow: 0 0 13px rgba(91,235,194,.9);
}
.login-scene-robot-arm {
    position: absolute;
    top: 195px;
    width: 43px;
    height: 112px;
    border: 1px solid rgba(255,255,255,.76);
    border-radius: 24px;
    background: linear-gradient(145deg, rgba(255,255,255,.9), rgba(147,126,230,.86));
    box-shadow: inset 7px 5px 14px rgba(255,255,255,.5), 0 10px 24px rgba(84,63,176,.16);
}
.login-scene-robot-arm-left {
    left: 0;
    transform: translateZ(4px) rotate(12deg);
}
.login-scene-robot-arm-right {
    right: 0;
    transform: translateZ(4px) rotate(-12deg);
}
.st-key-login-card [data-testid="InputInstructions"] {
    display: none !important;
}
.login-orb {
    position: relative;
    width: 82px;
    height: 82px;
    margin: 0 auto 18px;
    display: flex;
    align-items: center;
    justify-content: center;
    border-radius: 50%;
    color: white;
    font-size: 38px;
    background: radial-gradient(circle at 30% 25%, #E7DFFF, #A58AF5 36%, #6545D8 78%);
    box-shadow: 0 14px 34px rgba(101,69,216,.32), inset 0 4px 10px rgba(255,255,255,.62);
    transform-style: preserve-3d;
    animation: loginFloat3D 4s ease-in-out infinite, loginGlow3D 3s ease-in-out infinite;
}
.login-orb::after {
    content: "";
    position: absolute;
    inset: -9px;
    border: 1px solid rgba(118,98,232,.32);
    border-radius: 50%;
    transform: rotateX(68deg) rotateY(-12deg);
    animation: loginOrbit3D 7s linear infinite;
}
.login-orb-core {
    z-index: 2;
    transform: translateZ(22px);
    text-shadow: 0 3px 14px rgba(255,255,255,.55);
}
.login-orbit-ring {
    position: absolute;
    inset: -12px;
    border: 1px solid rgba(118,98,232,.28);
    border-radius: 50%;
    pointer-events: none;
    transform-style: preserve-3d;
}
.login-orbit-ring-one {
    transform: rotateX(68deg) rotateY(-12deg);
    animation: loginOrbit3D 8s linear infinite;
}
.login-orbit-ring-two {
    inset: -5px;
    border-style: dashed;
    border-color: rgba(165,138,245,.38);
    transform: rotateY(68deg) rotateX(18deg);
    animation: loginOrbitReverse3D 11s linear infinite;
}
.login-orb-spark {
    position: absolute;
    top: -10px;
    right: -7px;
    z-index: 3;
    color: #A58AF5;
    font-size: 15px;
    text-shadow: 0 0 14px rgba(118,98,232,.55);
    animation: loginSpark3D 2.4s ease-in-out infinite;
}
.login-hero h1 {
    font-size: clamp(1.7rem, 2.4vw, 2.3rem);
    line-height: 1.15;
    transform: perspective(900px) rotateX(2deg);
    text-shadow: 0 8px 24px rgba(101,69,216,.12);
}
.st-key-login-card {
    width: 100%;
    max-width: 600px;
    margin: 0 auto;
    border-radius: 24px;
    background: rgba(255,255,255,.86);
    box-shadow: 0 20px 55px rgba(53,43,100,.12), inset 0 1px 2px white;
    transform-style: preserve-3d;
    transition: transform .35s ease, box-shadow .35s ease;
}
.st-key-login-card:hover {
    transform: perspective(1200px) translateY(-4px) rotateX(1deg);
    box-shadow: 0 28px 65px rgba(90,70,170,.18), inset 0 1px 2px white;
}
.st-key-login-card [data-testid="stFormSubmitButton"] button {
    color: white;
    border: 0;
    background: linear-gradient(120deg, #6651D8, #A08AF4);
    box-shadow: 0 8px 20px rgba(105,81,216,.2);
}
.st-key-login-card [data-testid="stFormSubmitButton"] button:hover {
    color: white;
    background: linear-gradient(120deg, #5843C6, #9075F2);
}
.login-hero .brand {
    padding-top: 0;
}
.login-hero .brand-sub {
    margin-bottom: 24px;
}
.login-hero h1 {
    color: #30294E;
    font-weight: 900;
    letter-spacing: -1px;
}
.login-hero p {
    color: #9692AA;
}
@keyframes loginFloat3D {
    0%, 100% { transform: perspective(700px) translateY(0) rotateX(0) rotateY(0); }
    50% { transform: perspective(700px) translateY(-10px) rotateX(8deg) rotateY(-10deg); }
}
@keyframes loginGlow3D {
    0%, 100% { box-shadow: 0 14px 34px rgba(101,69,216,.25), inset 0 4px 10px rgba(255,255,255,.62); }
    50% { box-shadow: 0 20px 48px rgba(101,69,216,.42), inset 0 4px 10px rgba(255,255,255,.72); }
}
@keyframes loginOrbit3D {
    from { transform: rotateX(68deg) rotateY(-12deg) rotateZ(0); }
    to { transform: rotateX(68deg) rotateY(-12deg) rotateZ(360deg); }
}
@keyframes loginOrbitReverse3D {
    from { transform: rotateY(68deg) rotateX(18deg) rotateZ(0); }
    to { transform: rotateY(68deg) rotateX(18deg) rotateZ(-360deg); }
}
@keyframes loginSpark3D {
    0%, 100% { opacity: .55; transform: translate3d(0, 0, 12px) scale(.8); }
    50% { opacity: 1; transform: translate3d(2px, -5px, 24px) scale(1.15); }
}
@keyframes loginSphereDrift {
    0%, 100% { transform: translate3d(0, 0, -20px) rotateX(-5deg) rotateY(5deg); }
    50% { transform: translate3d(0, 24px, 35px) rotateX(5deg) rotateY(-8deg); }
}
@keyframes loginGridDrift {
    from { background-position: 0 0; }
    to { background-position: 0 58px; }
}
@keyframes loginRobotFloat {
    0%, 100% { transform: perspective(900px) translate3d(0, 0, 0) rotateY(-7deg); }
    50% { transform: perspective(900px) translate3d(0, -16px, 28px) rotateY(7deg); }
}
@keyframes loginRobotPulse {
    0%, 100% { filter: brightness(.9); }
    50% { filter: brightness(1.3); }
}
@keyframes loginRobotBlink {
    0%, 46%, 54%, 100% { transform: scaleY(1); }
    50% { transform: scaleY(.12); }
}
@media (prefers-reduced-motion: reduce) {
    .login-orb, .login-orb::after, .login-orbit-ring, .login-orb-spark,
    .login-scene-grid, .login-scene-sphere, .login-scene-orbit,
    .login-scene-robot, .login-scene-robot * {
        animation: none !important;
    }
}
</style>
""", unsafe_allow_html=True)

st.markdown("""
<style>
.stApp {
    font-size: 16px;
}
.stApp [data-testid="stMarkdownContainer"] p {
    font-size: 16px;
    line-height: 1.6;
}
.stApp [data-testid="stCaptionContainer"] p {
    font-size: 14px;
    line-height: 1.5;
}
.stApp [data-testid="stWidgetLabel"] p,
.stApp label {
    font-size: 16px !important;
    font-weight: 600;
    line-height: 1.45;
}
.stApp [data-testid="stTextInput"] input,
.stApp [data-testid="stTextArea"] textarea,
.stApp [data-testid="stSelectbox"] [role="combobox"],
.stApp [data-testid="stDateInput"] input,
.stApp [data-testid="stChatInput"] textarea {
    font-size: 16px !important;
    line-height: 1.5;
}
.stApp [data-testid="stTextInput"] input,
.stApp [data-testid="stSelectbox"] [role="combobox"],
.stApp [data-testid="stDateInput"] input {
    min-height: 46px;
}
.stApp [data-testid="stTextArea"] textarea {
    min-height: 100px;
}
.stApp .stButton button,
.stApp [data-testid="stFormSubmitButton"] button {
    min-height: 44px;
    font-size: 16px !important;
    font-weight: 700;
}
.stApp [data-testid="stAlert"] {
    font-size: 15px;
}
.stApp [data-testid="stChatMessage"] p {
    font-size: 16px;
    line-height: 1.6;
}
.stApp [data-testid="stMarkdownContainer"] h3 {
    font-size: 22px;
    line-height: 1.3;
}
.stApp [data-testid="stMetricLabel"] p {
    font-size: 14px;
}
.stApp [data-testid="stMetricValue"] {
    font-size: 28px;
}
[data-testid="stSidebar"] p {
    font-size: 15px;
}
[data-testid="stSidebar"] h3 {
    font-size: 19px;
}
.login-hero .brand {
    font-size: 31px;
}
.login-hero .brand-sub {
    font-size: 12px;
    letter-spacing: 2px;
}
.login-hero h1 {
    font-size: clamp(2rem, 3vw, 2.8rem);
}
.login-hero p {
    font-size: 18px;
}
.stat-title {
    letter-spacing: .7px;
}
@media (max-width: 720px) {
    .hero {
        padding: 28px 24px;
    }
    .hero h1 {
        font-size: 32px;
    }
    .chat-header h2 {
        font-size: 30px;
    }
    .login-hero p {
        font-size: 16px;
    }
}
@media (max-width: 900px) {
    [data-testid="stMainBlockContainer"] {
        padding-left: 1.25rem !important;
        padding-right: 1.25rem !important;
    }
    .stHorizontalBlock {
        flex-wrap: wrap !important;
        gap: 1rem !important;
    }
    .stHorizontalBlock > [data-testid="column"] {
        flex: 1 1 100% !important;
        width: 100% !important;
        min-width: 0 !important;
    }
    .stat-card {
        min-height: 0;
    }
    .login-scene-robot {
        top: 4%;
        right: -85px;
        opacity: .2;
        transform: scale(.72);
        transform-origin: top right;
    }
}
@media (max-width: 600px) {
    [data-testid="stMainBlockContainer"] {
        padding: 1.25rem .85rem 2rem !important;
    }
    .login-hero {
        padding: 8px 0 14px;
    }
    .login-hero .brand {
        font-size: 27px;
    }
    .login-hero .brand-sub {
        font-size: 10px;
        letter-spacing: 1.7px;
        margin-bottom: 16px;
    }
    .login-hero h1 {
        font-size: clamp(1.8rem, 8vw, 2.25rem);
    }
    .login-hero p {
        font-size: 15px;
        line-height: 1.5;
    }
    .login-orb {
        width: 68px;
        height: 68px;
        margin-bottom: 14px;
        font-size: 32px;
    }
    .st-key-login-card {
        max-width: 100%;
        border-radius: 20px;
    }
    .st-key-login-card > div {
        padding: 1rem !important;
    }
    .st-key-login-card [role="tablist"] {
        gap: .75rem;
    }
    .st-key-login-card [role="tab"] {
        font-size: 15px;
        padding-left: .35rem;
        padding-right: .35rem;
    }
    .stApp .stButton button,
    .stApp [data-testid="stFormSubmitButton"] button {
        min-height: 48px;
    }
    .hero {
        padding: 24px 20px;
        border-radius: 20px;
        margin-bottom: 20px;
    }
    .hero h1 {
        font-size: clamp(1.7rem, 8vw, 2rem);
        line-height: 1.2;
    }
    .hero p,
    .chat-header p {
        font-size: 15px;
    }
    .chat-header {
        padding: 22px 18px;
        border-radius: 19px;
    }
    .chat-header h2 {
        font-size: clamp(1.55rem, 7vw, 1.9rem);
        line-height: 1.2;
    }
    .glass-panel {
        padding: 20px;
    }
    .stat-value {
        font-size: 24px;
        overflow-wrap: anywhere;
    }
    .login-scene-robot {
        top: -25px;
        right: -112px;
        opacity: .14;
        transform: scale(.58);
    }
    .login-scene-orbit {
        width: 125vw;
        height: 52vw;
        min-height: 170px;
    }
    .login-scene-sphere-one {
        width: 90vw;
        top: -16vh;
        right: -42vw;
    }
    .login-scene-sphere-two {
        width: 75vw;
        left: -38vw;
        bottom: -17vh;
    }
}
@media (max-width: 360px) {
    [data-testid="stMainBlockContainer"] {
        padding-left: .65rem !important;
        padding-right: .65rem !important;
    }
    .login-hero h1 {
        font-size: 1.7rem;
    }
    .st-key-login-card > div {
        padding: .8rem !important;
    }
    .st-key-login-card [role="tab"] {
        font-size: 14px;
    }
}
</style>
""", unsafe_allow_html=True)


database_error = None
database_ready = (
    st.session_state.get("database_schema_version") == DATABASE_SCHEMA_VERSION
)
if not database_ready:
    try:
        initialize_auth_database()
    except DatabaseError as error:
        database_error = str(error)
    else:
        st.session_state.database_schema_version = DATABASE_SCHEMA_VERSION
        database_ready = True

if (
    st.session_state.authenticated_user
    and st.session_state.account_profile is None
):
    try:
        st.session_state.account_profile = get_user_profile(
            st.session_state.authenticated_user
        )
    except DatabaseError as error:
        st.error(str(error))
        st.stop()

if not st.session_state.authenticated_user:
    render_login_page(database_ready, database_error)
    st.stop()

if (
    not st.session_state.account_profile.get("display_name", "").strip()
    or not st.session_state.account_profile.get("topic_context", "").strip()
):
    render_profile_setup()
    st.stop()


# ---------------- SIDEBAR ----------------

with st.sidebar:

    st.markdown(
        '<div class="brand">✦ Hindsight AI</div>',
        unsafe_allow_html=True
    )

    st.markdown(
        '<div class="brand-sub">INTELLIGENT SUPPORT PLATFORM</div>',
        unsafe_allow_html=True
    )

    profile = st.session_state.account_profile or {}
    st.caption("Signed in as " + (
        profile.get("display_name") or st.session_state.authenticated_user
    ))
    st.button(
        "Log out",
        use_container_width=True,
        on_click=logout
    )

    st.divider()

    st.markdown("### Workspace")

    pages = ["Overview", "AI Conversations", "My Interests", "Follow-ups"]
    if st.session_state.page == "Customers":
        st.session_state.page = "My Interests"

    st.radio(
        "Navigation",
        pages,
        key="page",
        label_visibility="collapsed"
    )

    st.button(
        "＋ New Conversation",
        use_container_width=True,
        on_click=start_new_conversation
    )

    st.divider()

    st.markdown(
        '<span class="online-dot"></span> AI Assistant Online',
        unsafe_allow_html=True
    )

    st.caption("Powered by Gemini AI")


# ---------------- OVERVIEW ----------------

if st.session_state.page == "Overview":

    st.markdown("""
    <div class="hero">
        <div class="eyebrow">WELCOME TO YOUR WORKSPACE</div>
        <h1>Support, made intelligent. ✨</h1>
        <p>Your AI-powered customer experience starts here.</p>
    </div>
    """, unsafe_allow_html=True)

    c1, c2, c3 = st.columns(3)

    cards = [
        ("💬", "TOTAL MESSAGES", len(st.session_state.history)),
        ("✦", "AI ASSISTANT", "ONLINE"),
        (
            "👤",
            "YOUR WORKSPACE",
            st.session_state.account_profile["display_name"]
        )
    ]

    for col, card in zip([c1, c2, c3], cards):

        with col:
            st.markdown(f"""
            <div class="stat-card">
                <div class="stat-icon">{card[0]}</div>
                <div class="stat-title">{card[1]}</div>
                <div class="stat-value">{card[2]}</div>
            </div>
            """, unsafe_allow_html=True)

    st.write("")

    left, right = st.columns([1.6, 1])

    with left:

        st.markdown("""
        <div class="glass-panel">
            <h3>✦ Your AI workspace</h3>
            <p style="color:#9690AA">
            Chat with AI, organize customer follow-ups, and get answers
            tailored to the topics and goals that matter to you.
            </p>
        </div>
        """, unsafe_allow_html=True)

    with right:

        st.markdown("""
        <div class="glass-panel">
            <h3>🚀 System status</h3>
            <p style="color:#25B982">● Interface ready</p>
            <p style="color:#9690AA">Gemini integration configured separately.</p>
            <p style="color:#9690AA">Memory: Local and persistent</p>
        </div>
        """, unsafe_allow_html=True)


# ---------------- AI CONVERSATIONS ----------------

elif st.session_state.page == "AI Conversations":

    st.markdown("""
    <div class="chat-header">
        <div class="eyebrow">HINDSIGHT INTELLIGENCE</div>
        <h2>Let's solve something. ✦</h2>
        <p>Your AI support assistant is ready to help.</p>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("""
    <div class="ai-orb-wrap">
        <div class="ai-orb">✦</div>
        <div>
            <div class="ai-orb-label">HINDSIGHT AI</div>
            <div style="font-size:14px;color:#9690AA">
                Your intelligent assistant is ready
            </div>
            <div style="font-size:13px;color:#32B98A">
                ● Online
            </div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    left, right = st.columns([2.5, 1])

    with left:

        st.markdown("### Conversation")

        if not st.session_state.history:

            st.markdown("""
            <div class="glass-panel">
                <h3>👋 Hello! Welcome to Hindsight AI.</h3>
                <p style="color:#9690AA">
                I'm your intelligent customer support assistant.
                Ask me anything and I'll do my best to help.
                </p>
            </div>
            """, unsafe_allow_html=True)

        for message in st.session_state.history:

            with st.chat_message(message["role"]):
                st.write(message["content"])

        question = st.chat_input("Write your message here...")

        if question:

            previous_history = st.session_state.history.copy()
            conversation_id = st.session_state.conversation_id

            try:
                memory_context = load_recent_messages(
                    st.session_state.customer,
                    exclude_conversation_id=conversation_id,
                    owner=st.session_state.authenticated_user
                )
                save_message(
                    st.session_state.customer,
                    conversation_id,
                    "user",
                    question,
                    owner=st.session_state.authenticated_user
                )
            except MemoryStoreError as error:
                st.error(str(error))
                st.stop()

            st.session_state.history.append({
                "role": "user",
                "content": question
            })

            with st.chat_message("user"):
                st.write(question)

            with st.chat_message("assistant"):

                answer = st.write_stream(
                    stream_answer(
                        question,
                        previous_history,
                        memory_context,
                        st.session_state.account_profile
                    ),
                    cursor="▍"
                )

            st.session_state.history.append({
                "role": "assistant",
                "content": answer
            })

            if answer and not answer.startswith("AI Error:"):
                try:
                    save_message(
                        st.session_state.customer,
                        conversation_id,
                        "assistant",
                        answer,
                        owner=st.session_state.authenticated_user
                    )
                except MemoryStoreError as error:
                    st.error(str(error))

            st.rerun()

    with right:

        st.markdown("""
        <div class="glass-panel">
            <div style="font-size:32px;">👤</div>
            <h3>Your Profile</h3>
            <p style="color:#9690AA">Personalized AI context</p>
        </div>
        """, unsafe_allow_html=True)

        st.write("**" + st.session_state.account_profile["display_name"] + "**")
        st.caption(st.session_state.account_profile["topic_context"])

        st.metric(
            "Total Messages",
            len(st.session_state.history)
        )

        export_text = "\n\n".join(
            "{}: {}".format(
                "You" if message["role"] == "user" else "Hindsight AI",
                message["content"]
            )
            for message in st.session_state.history
        )
        st.download_button(
            "Download conversation",
            data=export_text,
            file_name="hindsight-conversation.txt",
            mime="text/plain",
            use_container_width=True,
            disabled=not st.session_state.history
        )

        st.divider()

        st.markdown("**AI Memory**")
        try:
            saved_message_count = count_messages(
                st.session_state.customer,
                owner=st.session_state.authenticated_user
            )
            st.info(
                f"Local memory active · {saved_message_count} saved messages"
            )
        except MemoryStoreError as error:
            st.error(str(error))

        st.button(
            "Clear Conversation",
            use_container_width=True,
            on_click=clear_conversation
        )
        if st.session_state.pop("conversation_cleared", False):
            st.success("Current conversation cleared. You can start fresh.")


# ---------------- MY INTERESTS ----------------

elif st.session_state.page == "My Interests":

    st.markdown("""
    <div class="hero">
        <div class="eyebrow">MAKE YOUR ASSISTANT YOURS</div>
        <h1>What are you interested in? ✨</h1>
        <p>Tell Hindsight AI what you care about so it can tailor suggestions and explanations.</p>
    </div>
    """, unsafe_allow_html=True)

    profile = st.session_state.account_profile
    with st.container(border=True):
        st.markdown("### Your profile")
        st.write("**Name:** " + profile["display_name"])
        st.caption(
            "Interests are private to your account and included as background "
            "when you chat with the AI."
        )

        with st.form("update_interests_form"):
            updated_interests = st.text_area(
                "Topics, interests, and goals",
                value=profile["topic_context"],
                placeholder=(
                    "For example: small business, personal finance, fitness, "
                    "learning Python, or customer support."
                ),
                help="Separate topics with commas or put each one on a new line.",
                max_chars=1500,
                height=150
            )
            save_interests = st.form_submit_button(
                "Save my interests",
                use_container_width=True
            )

        if save_interests:
            try:
                updated_profile = update_user_profile(
                    st.session_state.authenticated_user,
                    profile["display_name"],
                    updated_interests
                )
            except (AuthenticationError, DatabaseError) as error:
                st.error(str(error))
            else:
                st.session_state.account_profile = updated_profile
                st.success("Your interests are saved and will guide future AI replies.")


# ---------------- CUSTOMER FOLLOW-UPS ----------------

elif st.session_state.page == "Follow-ups":

    st.markdown("""
    <div class="hero">
        <div class="eyebrow">CUSTOMER CARE, FOLLOWED THROUGH</div>
        <h1>Never miss the next step. ✨</h1>
        <p>Keep customer callbacks and support actions organized.</p>
    </div>
    """, unsafe_allow_html=True)

    with st.container(border=True):
        st.markdown("### Add a follow-up")
        with st.form("follow_up_form", clear_on_submit=True):
            task_title = st.text_input(
                "Follow-up",
                placeholder="e.g. Send the replacement tracking details",
                max_chars=120
            )
            task_customer = st.text_input(
                "Customer or contact",
                placeholder="Enter a customer or contact name"
            )
            task_due_date = st.date_input("Due date", value=date.today())
            task_details = st.text_area(
                "Notes (optional)",
                placeholder="Add a short reminder or useful context.",
                max_chars=1000
            )
            create_task = st.form_submit_button(
                "Save follow-up",
                use_container_width=True
            )

        if create_task:
            try:
                create_follow_up(
                    st.session_state.authenticated_user,
                    task_customer,
                    task_title,
                    task_due_date,
                    task_details
                )
            except DatabaseError as error:
                st.error(str(error))
            else:
                st.success("Follow-up saved.")

    try:
        follow_ups = list_follow_ups(st.session_state.authenticated_user)
    except DatabaseError as error:
        st.error(str(error))
        st.stop()

    open_follow_ups = [task for task in follow_ups if not task["is_complete"]]
    completed_follow_ups = [task for task in follow_ups if task["is_complete"]]

    st.metric("Open follow-ups", len(open_follow_ups))
    open_tab, completed_tab = st.tabs([
        f"Open ({len(open_follow_ups)})",
        f"Completed ({len(completed_follow_ups)})"
    ])

    def render_follow_up_tasks(tasks):
        if not tasks:
            st.info("Nothing here yet.")
            return

        for task in tasks:
            with st.container(border=True):
                st.markdown("#### " + task["title"])
                st.caption(task["customer"] + " · Due " + task["due_date"])
                if (
                    not task["is_complete"]
                    and task["due_date"] < date.today().isoformat()
                ):
                    st.warning("This follow-up is overdue.")
                if task["details"]:
                    st.write(task["details"])

                action, remove = st.columns(2)
                with action:
                    action_label = (
                        "Reopen" if task["is_complete"] else "Mark complete"
                    )
                    if st.button(
                        action_label,
                        key=f"follow_up_toggle_{task['id']}",
                        use_container_width=True
                    ):
                        try:
                            set_follow_up_completed(
                                st.session_state.authenticated_user,
                                task["id"],
                                not task["is_complete"]
                            )
                        except DatabaseError as error:
                            st.error(str(error))
                        else:
                            st.rerun()

                with remove:
                    if st.button(
                        "Delete",
                        key=f"follow_up_delete_{task['id']}",
                        use_container_width=True
                    ):
                        try:
                            delete_follow_up(
                                st.session_state.authenticated_user,
                                task["id"]
                            )
                        except DatabaseError as error:
                            st.error(str(error))
                        else:
                            st.rerun()

    with open_tab:
        render_follow_up_tasks(open_follow_ups)

    with completed_tab:
        render_follow_up_tasks(completed_follow_ups)
