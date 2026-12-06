# FRIDAY NIGHT

A fuzzy event recommender for Bern, made for the Fuzzy Sets & Systems course. You answer a few
questions about when you're free, your budget, where you start, your energy, what you're into and
who's coming, and it ranks events by how well they fit, using fuzzy membership functions instead of
hard filters. The full documentation is in [Deliverable 5 Documentation.docx](Deliverable%205%20Documentation.docx).

## RUN IT

```
python -m pip install -r requirements.txt
python app.py
```

Then open http://127.0.0.1:5000 in your browser.

We'd love your feedback! Please fill in our survey:
https://docs.google.com/forms/d/e/1FAIpQLSfp4w0fWCHzh-wYZ9MEOKBk7wDAiz3R_b0ZkG5mtudU-orYCw/viewform

## HOW IT WORKS

The website (event-search/filters.html) asks the questions in 5 steps and sends the answers to
app.py. Every event then gets a score from 0 to 1 for each question: energy, time, keywords and
the date filter are Marlene's functions, money, group size and the kids rating are Fiona's, and the
trip (distance, best way to get there, cost and effort compared to your energy) is Sam's. Price,
energy, group size, kids and each keyword have a "How much does it matter?" choice. It sets how
strict that membership function is, and it is the weight of that score in Fiona's relevance score,
a weighted average of all the scores. The events are shown best first.

The results page also has an evening map: every event by start time and energy, coloured by its
kind of night (calm evening, out and about, big night out), found with fuzzy c-means. A grey bubble
shows what you picked (time fit x energy fit), so you can see which events are close to it and how
far away the others are. Click a dot to open that event's page.

"Why am I seeing this?" (Marlene's): on an event's page, click a score under "How well it fits you"
to see that membership function with a dot where this event sits on your curve.

```
app.py                             connects the website to the Python code
event-search/filters.html          the website
Fuzzy/event_data.py                all events (made up and real Bern events)
Fuzzy/marlenes_part.py             energy, time, keyword and date functions
Fuzzy/fionas_part.py               money, group size and kids functions, and the ranking
Fuzzy/Samuels_Fuzzy_Functions.py   trip planning (distance, transport, effort)
Fuzzy/clusters.py                  the three kinds of night (fuzzy c-means) for the evening map
Fuzzy/util.py                      points for the membership graphs, the "why" graphs and the evening map on the website
notebooks/                         the notebooks with plots of the membership functions
```

Each file in Fuzzy/ (except util.py) can be run on its own to test it, for example: `python Fuzzy/fionas_part.py`

## CONTRIBUTIONS

Sam:
- GitHub
- Front end / UI
- Membership functions - Distance
- Link UI and notebook
- Google Doc

Fiona:
- Membership functions - Money
- Membership functions - Group Size Kids
- Calc score
- List score
- Sample Data
- Google Doc

Marlene:
- Membership functions - Energy
- Membership functions - Time/Date
- Keyword Calculations
- Google Doc set up documentation
- Evaluation form
