# UrbanPulse - Engineering Results

## Real Data and Geospatial Analytics

| Metric | Measured result |
|---|---:|
| Valid transport stop coordinates | 53,708 |
| Excluded coordinates | 0 |
| Occupied spatial cells | 4,980 |
| Spatial resolution | 1 km |
| Metric coordinate system | EPSG:2154 |
| Directed graph nodes | 35,594 |
| Directed graph edges | 54,443 |
| Scheduled connection occurrences | 13,818,108 |
| Weakly connected components | 61 |
| Largest component coverage | 94.38% |

## Machine Learning Evaluation

| Metric | Gradient boosting | Baseline |
|---|---:|---:|
| MAE | 352.25 | 343.58 |
| RMSE | 695.08 | 787.53 |

Training observations: 21,503

Testing observations: 5,462

RMSE improvement: 11.74%

MAE change: +2.52%

The gradient boosting model reduces RMSE but
does not outperform the route-average baseline
on MAE.

The evaluation uses held-out schedule hours.
It is not a future-date forecasting benchmark.

No actual passenger-demand observations were used.

## Hypothetical Disruption Scenarios

| Closed hubs | Removed edges | Connection loss |
|---:|---:|---:|
| 1 | 21 | 0.02796% |
| 3 | 49 | 0.03922% |
| 5 | 75 | 0.04364% |
| 10 | 168 | 0.08891% |


## Reliability and Monitoring

- Evaluation checks: 8/8
- Recorded analytics compute time: 15.927 seconds
- Paid API calls: 0

The recorded runtime covers analytical phases 4-8,
not downloading, ingestion, frontend installation
or end-to-end application deployment.

## Scope and Limitations

This project analyses scheduled public transport.

Disruption results are hypothetical graph scenarios.
They do not measure actual passenger delays.

Model performance is reported without selecting
only favorable evaluation metrics.

Public redistribution permissions remain subject
to dataset licence review.
