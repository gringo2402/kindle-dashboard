# Kindle dashboard

Draws a 600×800 greyscale weather dashboard for a jailbroken Kindle 4 every 30 minutes and publishes it at
`https://gringo2402.github.io/kindle-dashboard/dash.png`. The Kindle runs
[kindle-dash](https://github.com/pascalw/kindle-dash) and downloads that image on a schedule.

- **Weather:** [Open-Meteo](https://open-meteo.com/) (free, no key). Place and coordinates are in `config.json`.
- **To-do list:** edit `todo.txt`, one item per line. While it is empty, a quote from `quotes.txt` is shown.
- **Redraw now:** Actions → Render dashboard → Run workflow.

Everything in this repository is public.
