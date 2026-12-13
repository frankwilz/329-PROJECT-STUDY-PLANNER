# Simulation results

Planning date: 2026-12-02. These runs use the local test calendar.

| Scenario | Rest EU | Light EU | Intense EU | Choice |
| --- | ---: | ---: | ---: | --- |
| Struggling student | 13.21 | 10.74 | 16.35 | intense |
| Balanced student | 52.77 | 66.22 | 61.00 | light |
| Advanced student | 86.53 | 73.30 | 49.59 | rest |
| Same student: all concepts easy | 61.17 | 72.72 | 62.41 | light |
| Same student: all concepts hard | 35.61 | 50.70 | 55.32 | intense |

## Calendar scheduling

The balanced case imports the exam date and saves light review after the 9–11 AM lecture. The saved calendar contains the lecture, exam, and the new 11 AM–noon review.
See [balanced/calendar.json](balanced/calendar.json).

## Replanning

Updated observations change intense to rest. The same calendar event is updated; one event remains.

The controlled easy/hard comparison holds mastery, stress, deadline, and utility weights fixed.
The model's probabilities are handcrafted assumptions, not measured student outcomes.
