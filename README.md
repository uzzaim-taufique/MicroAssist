# MicroAssist

An AI assistant that helps electronics students choose a microcontroller.
Built with the Google AI (Gemini) API. EC-360 Software Engineering, NUST.

Team: Uzzaim Taufique, Hammad Siddiqui, Umar Yasir, Abdullah

## How to run

You need Python 3.10 or newer.

1. Download the project:
```
   git clone https://github.com/uzzaim-taufique/MicroAssist.git
   cd MicroAssist
```
2. Install the libraries:
```
   pip install -r requirements.txt
```
3. Add your API key: copy `.env.example` to a new file called `.env`
   and paste your key from https://aistudio.google.com/apikey
4. Start the app:
```
   python main.py
```

## How to enter your requirements

When the app starts, it asks: "Describe your project requirements".
Type a short description and press **Enter**. Example:

```
I want to build a room-monitoring system with a temperature sensor and Wi-Fi connectivity.
```

Spaces at the start and end of your text are removed automatically.
The words inside your description are not changed.

## Run the tests

```
python -m unittest discover -v
```
The tests use a fake AI client, so they need no internet or API key.

## Help with error messages

See [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md).

## Use the web page (Sprint 4)

MicroAssist also has a web page, so you do not need the terminal.

1. Install the requirements (once): `py -m pip install -r requirements.txt`
2. Make sure your `.env` file has your `GEMINI_API_KEY`.
3. Start the page: `py -m streamlit run app.py`
4. Your browser opens at `http://localhost:8501`. If it does not, open that address yourself.
5. Type your project requirements or your problem in the box at the bottom and press Enter.

Each answer shows:
- which agent answered (Recommendation agent or Debugging agent)
- the answer itself
- for recommendations, a **green** box if every part and value matched the database, or a **yellow** box listing anything that could not be verified
- "Database searches made by the AI": the searches Gemini made in the verified database (function calling)

Use **Clear chat** in the sidebar to start again. Stop the page with **Ctrl + C** in the terminal.

## Before a demo: check the models

Google's free models are sometimes busy or out of quota. Run this first:

```
py check_models.py
```

It shows which models are working and which one to put in `MICROASSIST_MODEL` in `.env`.
MicroAssist also retries by itself when Google is busy, switches to backup models, and saves answers for 24 hours (`cache/`), so a repeated question does not use any quota.