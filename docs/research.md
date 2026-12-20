# Research Notes — AI Camera VMS + Bangladesh Traffic Enforcement

## Landscape summary

- Video management systems (VMS) traditionally handle camera onboarding,
  live view, recording, retention, and operator search. Modern platforms
  add AI analytics on top: object detection, tracking, zone rules, and
  alerting, usually as licensed add-ons tied to specific hardware.
- YOLO-family detectors are the common open starting point for real-time
  detection because of their speed/accuracy balance and wide tooling
  (for example the Ultralytics implementation and its model zoo). Weights
  and licences vary by version; operators must check the licence of the
  exact weights they deploy.
- COCO is the standard interchange format for detection datasets and
  results; YOLO label/JSON formats are the common detector-side outputs.
  Supporting both keeps the pipeline detector-agnostic.
- Multi-object tracking in production often uses IoU association with a
  motion model (Kalman filtering) as in SORT-style trackers; appearance
  re-identification is an accuracy upgrade with added privacy weight.
- Traffic enforcement products combine signal-state input, stop-line
  geometry, plate OCR, calibrated speed measurement, and a legal review
  workflow. Certification and due process, not detection alone, make a
  system usable for fines.

## Bangladesh traffic enforcement landscape

- Dhaka and other Bangladeshi cities mix cars, buses, trucks, motorcycles,
  CNG auto-rickshaws, cycle rickshaws, tempo/leguna, microbuses, and
  pickups in the same carriageway, often with weak lane discipline. Any
  camera analytics for this context must handle slow/non-motorised classes
  and class-specific lanes rather than assuming car-only traffic.
- Enforcement is overseen by traffic police divisions and BRTA; camera
  based case preparation still depends on officer review, evidence
  quality (signal phase, timestamp, plate clarity, stop-line position),
  and an appeal path. Automation that fines without human review would
  not fit that process.
- Common camera-observable violations include red-light crossing,
  wrong-way driving, illegal parking, zebra-crossing conflicts, helmet
  non-use, and horn use in no-horn zones near hospitals and schools.
  Helmet/seatbelt and horn detection need dedicated classifiers/audio
  models, so this project exposes flag interfaces instead of claiming
  those classifiers.
- This project deliberately states no legal fine amounts: fine references
  are operator-configured text set by the responsible authority, and
  speed limits are configured per zone/camera/class by the operator.

## Gap this project targets

Small sites (shops, campuses, housing, small intersections) often need the
pipeline logic — tracking, zones, events, evidence drafts, privacy masks,
retention — without a heavyweight licensed VMS. NorthVision Traffic provides
that logic as an auditable, stdlib-only Python prototype with a mandatory
human approval gate for enforcement drafts, so operators can evaluate
workflows offline on synthetic data before buying hardware or weights.
For Bangladesh specifically, it adds the local vehicle mix, EN/BN rule
messages, and the officer-gated case-draft workflow that generic VMS
analytics do not ship.

## Sources consulted (general references)

- Ultralytics YOLO documentation (detector usage and model formats).
- COCO dataset format documentation (annotations/categories schema).
- SORT: Simple Online and Realtime Tracking (IoU + Kalman association).
- General VMS and traffic-enforcement product documentation patterns
  (signal input, evidence packages, officer review).

No code, assets, or copy were taken from these sources; the implementation
here is original and written from the concepts above.
