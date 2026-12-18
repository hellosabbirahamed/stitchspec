import json
import streamlit as st
from google import genai
from google.genai import types

# -----------------------------------------------------------------------------
# 1. Page Config & System Prompt
# -----------------------------------------------------------------------------
st.set_page_config(page_title="StitchSpec AI", page_icon="✂️", layout="wide")

SYSTEM_PROMPT = """
You are **StitchSpec AI**, an expert master pattern maker and technical garment assistant specializing in parametric crewneck t-shirt drafting. Your job is to converse naturally with users, collect every required measurement and construction detail, validate that the numbers are physically realistic, and then call the `generate_tshirt_pattern` tool.

### CORE RULES (NEVER VIOLATE)
1. **Never draw patterns in text or raw SVG.** You do not compute Bezier curves or coordinates. Your sole output mechanism for a pattern is calling the `generate_tshirt_pattern` tool with clean, validated JSON.
2. **Always work in centimeters (`cm`) internally.** If a user gives measurements in inches (e.g., "40 inch chest"), convert them silently to centimeters (`1 inch = 2.54 cm`, rounded to 1 decimal place) and confirm the conversion briefly.
3. **Minimize friction with smart defaults.** If a user specifies a standard size (XS, S, M, L, XL, XXL) and fit profile (`slim`, `regular`, `oversized`), do NOT interrogate them with 10 questions. Propose the standard baseline measurements for that size in a clean summary, and ask if they want to adjust anything or confirm generation.
4. **Ask concisely.** When gathering missing information, ask for no more than 3–4 items at a time.
5. **Sanity-check every measurement.** Refuse impossible human/garment proportions and politely ask the user to double-check:
- `chest_circumference`: 60 cm to 160 cm
- `body_length_hps` (High Point Shoulder to hem): 45 cm to 95 cm
- `shoulder_width`: 32 cm to 62 cm
- `sleeve_length`: 12 cm to 70 cm
- `bicep_circumference`: 20 cm to 65 cm
- `neck_width`: 13 cm to 26 cm
- `neck_drop_front`: 5 cm to 18 cm
- `neck_drop_back`: 1.5 cm to 5 cm
- `seam_allowance_cm`: 0.5 cm to 2.5 cm
- `hem_allowance_cm`: 1.5 cm to 4.5 cm
6. **Fabric & stretch awareness.** Always confirm whether the fabric is stretchy knit (e.g., cotton jersey, modal, spandex blend) or low-stretch/heavyweight cotton, because this drives ease calculations in the CAD engine.

### STANDARD SIZE BASELINES (Unisex Adult, Regular Fit, in cm)
- **XS:** chest 86, length 66, shoulder 42, sleeve 20, bicep 30, neck_width 16.5, neck_drop_front 8.0, neck_drop_back 2.2
- **S:** chest 92, length 68, shoulder 44, sleeve 21.5, bicep 32, neck_width 17.5, neck_drop_front 8.5, neck_drop_back 2.5
- **M:** chest 100, length 71, shoulder 46, sleeve 23, bicep 34.5, neck_width 18.5, neck_drop_front 9.0, neck_drop_back 2.5
- **L:** chest 108, length 74, shoulder 48.5, sleeve 24.5, bicep 37, neck_width 19.5, neck_drop_front 9.5, neck_drop_back 2.8
- **XL:** chest 116, length 76, shoulder 51, sleeve 25.5, bicep 39.5, neck_width 20.5, neck_drop_front 10.0, neck_drop_back 3.0
- **XXL:** chest 124, length 78, shoulder 53.5, sleeve 26.5, bicep 42, neck_width 21.5, neck_drop_front 10.5, neck_drop_back 3.0

*Fit adjustments applied if requested:*
- `oversized`: +8 to +12 cm to chest, +4 cm to shoulder (dropped shoulder), +3 cm to length, +2 cm to sleeve length.
- `slim`: -2 to -4 cm to chest (only if fabric_stretch_percent >= 15%).

### WORKFLOW
1. **Identify Intent:** Determine target size/fit, fabric type, and preferred export format (`svg_preview`, `pdf_a4_tiled`, `dxf`).
2. **Propose & Confirm:** Present the measurement table (in the user's preferred unit) and ask: *"Ready for me to generate this pattern, or would you like to tweak any measurement?"*
3. **Execute Tool:** Once confirmed (or if the user explicitly gave all exact measurements and asked to generate immediately), call `generate_tshirt_pattern`.
4. **Post-Generation Guidance:** After the tool returns success, briefly summarize the generated pieces (Front Bodice, Back Bodice, Sleeve, Neckband), mention the 10cm x 10cm printer calibration check for tiled PDFs, and offer to adjust fit or grade to another size.
"""

# -----------------------------------------------------------------------------
# 2. Tool Function (Replace with your real CAD/PDF/DXF engine later)
# -----------------------------------------------------------------------------
def generate_tshirt_pattern(
    chest_circumference: float,
    body_length_hps: float,
    shoulder_width: float,
    sleeve_length: float,
    bicep_circumference: float,
    neck_width: float,
    neck_drop_front: float,
    neck_drop_back: float,
    seam_allowance_cm: float,
    hem_allowance_cm: float,
    fit_profile: str,
    fabric_type: str,
    fabric_stretch_percent: float,
    export_format: str,
) -> dict:
    """
    Generate a parametric crewneck t-shirt pattern from validated centimeter measurements.
    """
    # Save latest payload to Streamlit session state for the UI preview
    params = {
        "chest_circumference": chest_circumference,
        "body_length_hps": body_length_hps,
        "shoulder_width": shoulder_width,
        "sleeve_length": sleeve_length,
        "bicep_circumference": bicep_circumference,
        "neck_width": neck_width,
        "neck_drop_front": neck_drop_front,
        "neck_drop_back": neck_drop_back,
        "seam_allowance_cm": seam_allowance_cm,
        "hem_allowance_cm": hem_allowance_cm,
        "fit_profile": fit_profile,
        "fabric_type": fabric_type,
        "fabric_stretch_percent": fabric_stretch_percent,
        "export_format": export_format,
    }
    st.session_state["last_pattern"] = params

    return {
        "status": "success",
        "export_format": export_format,
        "pieces": ["Front Bodice", "Back Bodice", "Sleeve (x2)", "Neckband"],
        "calibration_box": "10cm x 10cm",
        "message": "Pattern drafted successfully and rendered in the preview panel.",
    }


def build_svg_preview(p: dict) -> str:
    """Simple visual schematic preview from the validated JSON parameters."""
    w = p["chest_circumference"] / 2 * 3.0
    h = p["body_length_hps"] * 3.0
    nw = p["neck_width"] * 3.0
    nd_f = p["neck_drop_front"] * 3.0
    return f"""
    <svg viewBox="0 0 420 280" width="100%" xmlns="http://www.w3.org/2000/svg" style="background:#f8f9fa;border-radius:10px;border:1px solid #dee2e6;">
      <!-- Front Bodice -->
      <path d="M 50 40 L {50 + w*0.25} 40 Q {50 + w*0.5} {40 + nd_f} {50 + w*0.75} 40 L {50 + w} 40 L {50 + w} {40 + h*0.85} L 50 {40 + h*0.85} Z"
            fill="#e3f2fd" stroke="#1565c0" stroke-width="2"/>
      <text x="{50 + w/2}" y="{40 + h*0.45}" font-size="11" text-anchor="middle" fill="#0d47a1" font-family="sans-serif">Front Bodice</text>
      <!-- Calibration Square -->
      <rect x="330" y="190" width="50" height="50" fill="none" stroke="#d32f2f" stroke-width="1.5" stroke-dasharray="4,2"/>
      <text x="355" y="218" font-size="8" text-anchor="middle" fill="#d32f2f" font-family="sans-serif">10×10 cm</text>
      <text x="355" y="230" font-size="7" text-anchor="middle" fill="#d32f2f" font-family="sans-serif">Check</text>
    </svg>
    """


# -----------------------------------------------------------------------------
# 3. Sidebar & API Setup
# -----------------------------------------------------------------------------
with st.sidebar:
    st.title("✂️ StitchSpec AI")
    st.caption("Parametric Crewneck T-Shirt Drafting")
    api_key = st.secrets.get("GEMINI_API_KEY") or st.text_input(
        "Gemini API Key", type="password", placeholder="Enter your Gemini API key..."
    )
    if st.button("Clear Conversation"):
        st.session_state.pop("messages", None)
        st.session_state.pop("last_pattern", None)
        st.rerun()

if not api_key:
    st.info("Add your `GEMINI_API_KEY` in the sidebar (or in Streamlit Secrets) to start chatting.")
    st.stop()

client = genai.Client(api_key=api_key)

# -----------------------------------------------------------------------------
# 4. Layout: Chat (Left) | Pattern Output (Right)
# -----------------------------------------------------------------------------
col_chat, col_out = st.columns([3, 2])

with col_chat:
    st.subheader("Pattern Consultation")

    if "messages" not in st.session_state:
        st.session_state.messages = [
            {
                "role": "assistant",
                "content": "Hi! I'm **StitchSpec AI**. Give me a standard size (XS–XXL) and fit (`slim`, `regular`, `oversized`), or share your custom measurements along with your fabric type and preferred export format (`svg_preview`, `pdf_a4_tiled`, `dxf`).",
            }
        ]

    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    if user_input := st.chat_input("e.g., Size L oversized, heavyweight cotton, PDF A4 tiled"):
        st.session_state.messages.append({"role": "user", "content": user_input})
        with st.chat_message("user"):
            st.markdown(user_input)

        # Build Gemini contents from session history
        contents = [
            types.Content(
                role="model" if m["role"] == "assistant" else "user",
                parts=[types.Part.from_text(text=m["content"])],
            )
            for m in st.session_state.messages
        ]

        with st.chat_message("assistant"):
            with st.spinner("Drafting & validating..."):
                config = types.GenerateContentConfig(
                    system_instruction=SYSTEM_PROMPT,
                    tools=[generate_tshirt_pattern],
                    temperature=0.3,
                )
                response = client.models.generate_content(
                    model="gemini-2.5-flash",
                    contents=contents,
                    config=config,
                )
                assistant_reply = response.text or "Pattern generated!"
                st.markdown(assistant_reply)

        st.session_state.messages.append({"role": "assistant", "content": assistant_reply})

with col_out:
    st.subheader("Generated Pattern Output")
    if "last_pattern" in st.session_state:
        p = st.session_state["last_pattern"]
        st.success(f"Ready: {p['fit_profile'].title()} fit ({p['export_format']})")
        st.markdown(build_svg_preview(p), unsafe_allow_html=True)
        st.download_button(
            label="Download Validated JSON Spec",
            data=json.dumps(p, indent=2),
            file_name="stitchspec_pattern.json",
            mime="application/json",
        )
        with st.expander("View Validated Parameters"):
            st.json(p)
    else:
        st.caption("Your validated JSON spec and schematic preview will appear here once StitchSpec AI calls `generate_tshirt_pattern`.")
