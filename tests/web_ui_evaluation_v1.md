\# Web Interface Evaluation v1 (SCRUM-43)



\*\*What is tested:\*\* the MicroAssist web page (`py -m streamlit run app.py`)

\*\*Tested by:\*\* Syed Abdullah Taqi

\*\*Date:\*\* 6 December 2026

\*\*Model:\*\* gemini-3.5-flash-lite (chosen by py check\_models.py)



\## Acceptance criteria being checked (SCRUM-18)

1\. The page has a text box to enter requirements or problems.

2\. Responses appear clearly on the page.

3\. Previous messages in the session remain visible.

4\. Errors are shown as readable messages.



\## Test cases



| # | What I did | What should happen | What happened | Pass? |

|---|---|---|---|---|

| 1 | Opened the page | Title "MicroAssist", text box at the bottom, sidebar with model name | Title, text box, sidebar with "Model: gemini-3.5-flash-lite" and a Clear chat button were shown | Yes |

| 2 | Typed: I want to build a weather station with Wi-Fi. Which board should I use? | \[Recommendation agent], an answer, a green or yellow verification box, a "Database searches" section | \[Recommendation agent] recommended the ESP32 (ESP32-WROOM-32). A green box said it was verified in the database, and "Database searches made by the AI (1)" was shown | Yes |

| 3 | Typed: My ESP32 keeps restarting when the motor turns on. | \[Debugging agent] and an answer (no verification box) | \[Debugging agent] explained brownout and electrical noise with fixes. No verification box | Yes |

| 4 | Typed: hello | \[MicroAssist] and the clarification question | \[MicroAssist] asked whether I want a microcontroller for a new project or help with a problem | Yes |

| 5 | Scrolled up after tests 2-4 | All earlier questions and answers are still on the page | All earlier questions and answers were still visible | Yes |

| 6 | Typed the same question as test 2 again | Answer appears at once, label ends with "(saved answer)" | The label showed "\[Recommendation agent (saved answer)]" with the same answer and green box | Yes |

| 7 | Clicked "Clear chat" | The page is empty again | The page was empty again | Yes |



If Google is busy, the page may show a yellow/red message like "Google AI is busy...". Write down what you saw: a readable message (not a crash) is a PASS for criterion 4.



\## Result

7 of 7 passed. Before testing, py check\_models.py showed that gemini-3.8-flash, gemini-3.7-flash, gemini-3.6-flash and gemini-3.5-flash were busy (503/504), so I used gemini-3.5-flash-lite, which worked. I did not see a Google busy message on the page, so criterion 4 (readable errors) was not seen on the live page. It is covered by the automated tests in tests/test\_web\_app.py. Repeating the ESP32 restart question also showed "(saved answer)".



\## Screenshots

`docs/test-results/sprint4/web-01.png` ... `web-07.png`

