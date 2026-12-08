"""Ask the Navigator: prototype chat page. Answers only from sources/sources.csv (see assistant/)."""
import streamlit as st

from assistant.answer import BANNER, respond

st.warning(BANNER)
st.title("Ask the Navigator")
st.write("Ask a plain-English question about NHS or council services in England. "
         "I point you to checked public pages, with the source and the date it was last checked. "
         "I cannot give medical advice, I do not know your records, and I cannot say whether a service is right for you. "
         "Please do not type your name, address or health details.")
state = st.session_state.setdefault("ask_state", {})
history = st.session_state.setdefault("ask_history", [])
for role, text in history:
    with st.chat_message(role):
        st.markdown(text)
message = st.chat_input("Type your question")
if message:
    history.append(("user", message))
    with st.chat_message("user"):
        st.markdown(message)
    reply = respond(message, state)
    text = reply.text.replace("\n", "  \n")
    if reply.choices:
        text += "  \n  \nYou could reply: " + ", ".join(reply.choices)
    history.append(("assistant", text))
    with st.chat_message("assistant"):
        if reply.kind == "crisis":
            st.error(text)
        else:
            st.markdown(text)
if history and st.button("Start a new conversation"):
    st.session_state["ask_state"], st.session_state["ask_history"] = {}, []
    st.rerun()
