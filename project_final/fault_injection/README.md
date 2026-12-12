# Fault injection on the Astronomy Shop (run on your laptop)

This is the "reality check" from the midterm slides: break the real shop and
see what actually stops working, then compare it with the predicted risk.
It needs Docker, so it cannot run in the chat workspace.

## What it does

1. Starts the Astronomy Shop with Docker (`compose.yaml` + `compose.full.yaml`,
   no observability stack, to save memory).
2. Checks 12 user journeys through http://localhost:8080 (home page, product
   list, product page, recommendations, ads, currency list, add to cart, view
   cart, shipping quote, checkout, product image, flag admin page).
3. **Outages:** stops each of the 21 components one at a time, waits 20
   seconds, runs the journeys 3 times (a journey fails if it fails at least
   2 of 3 times), records which other containers stopped, then starts the
   component again and waits until everything works.
4. **Failure flags:** switches on 9 of the shop's built-in failure flags one at
   a time (for example `paymentFailure` at 100%), runs the journeys, and
   switches the flag back off.
5. Saves everything to `results/fault_injection.json`.

It takes about 30 to 45 minutes, plus the first download of the images.

## Before you start

- Install **Docker Desktop** and start it. In Settings → Resources, give it
  at least **8 GB of memory**.
- Free disk space: about **15 GB** for the images.
- Python 3.10 or newer. The script uses only the standard library.
- The `opentelemetry-demo` folder that is next to `project/` (commit e22afe5).

## Run it

Open PowerShell in the `project` folder, then:

```powershell
python fault_injection/run_faults.py --repo ../opentelemetry-demo
```

To test quickly first (2 outages only):

```powershell
python fault_injection/run_faults.py --repo ../opentelemetry-demo --only outage --components cart,flagd
```

When it finishes, analyse the results:

```powershell
python src/fault_analysis.py
```

This writes `results/final/fault_analysis.json` and
`figures/final/fault_vs_predicted.png`.

Stop the shop afterwards (in the `opentelemetry-demo` folder):

```powershell
docker compose -f compose.yaml -f compose.full.yaml down
```

## If something goes wrong

| Problem | What to do |
|---|---|
| `docker: command not found` | Start Docker Desktop, then open a new PowerShell window. |
| "The shop did not become healthy" | Give Docker more memory, or run `docker compose -f compose.yaml -f compose.full.yaml up -d` yourself and wait until http://localhost:8080 loads, then run the script again. |
| Port 8080 already in use | Close the program using it, or stop other Docker containers. |
| The script stopped half way | Run it again. It starts the shop and the stopped container again. Already measured components are overwritten. |

The script edits `src/flagd/demo.flagd.json` while testing flags and puts
each flag back afterwards. If it is interrupted during the flag test, run
`git checkout src/flagd/demo.flagd.json` in the `opentelemetry-demo` folder.
