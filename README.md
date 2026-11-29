# India Space Pulse

A minimal, real-data tracker of Indian orbital launches (ISRO & private launch providers) and active Indian-owned spacecraft in orbit (LEO & GEO).

## Data Sources & Math
- **Launches:** [The Space Devs Launch Library 2](https://ll.thespacedevs.com/2.2.0/)
- **Orbital Telemetry:** [CelesTrak GP/OMM](https://celestrak.org/)
- **Orbital Calculations:** Period, perigee/apogee altitude, and velocity are derived directly from OMM `MEAN_MOTION` and `ECCENTRICITY` using Kepler's Third Law.

## Auto-Sync
A daily GitHub Actions workflow (`fetch_space_data.py`) refreshes `data/india_space_pulse.json` automatically.
