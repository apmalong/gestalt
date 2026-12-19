::: gestalt.bullet.bullet
    options:
      heading_level: 1
      show_root_full_path: false

## Example

`kpis` holds four KPIs, each with its actual value, its goal and the tops of its poor, fair and good ranges, in the columns `kpi`, `actual`, `goal`, `poor`, `fair` and `good`:

```python
gestalt.bullet(kpis, x="actual", y="kpi", target="goal", ranges=["poor", "fair", "good"])
```
