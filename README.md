# 🛒 Black Friday Mall Chaos Simulator (CS313 AI Project)

An interactive 2D retail crowd and checkout queue simulation built with Python (`pygame-ce`) that compares **Traditional Blind Headcount Queuing** against an **AI-Driven Smart Routing & Resource Allocation System**.

## 🎯 Problem Statement
During peak shopping hours (such as Black Friday), customers typically join the checkout line with the fewest people, ignoring cart sizes and aisle congestion. Fast shoppers with 1–2 items get trapped behind full carts, increasing wait times and causing lost sales when frustrated shoppers abandon their carts.

## 🧠 AI Techniques Implemented
1. **Crowd-Aware A\* Pathfinding:** Navigates shoppers around shelves and dynamically penalizes congested aisles using a real-time crowd density grid.
2. **Heuristic Cost-Based Queue Assignment:** Evaluates each open lane using actual estimated processing time rather than headcount:
   $$\text{Wait Cost} = (\text{Total Items} \times \text{Scan Time}) + (\text{Queue Length} \times \text{Overhead}) + \text{Walk Time}$$
3. **Constraint-Based Dynamic Resource Allocation:** Automatically opens an **Express Lane ($\le 3$ items)** when queue load spikes and closes it when traffic subsides.
4. **Real-Time Fault Recovery:** Detects sudden cashier breakdowns and immediately redistributes displaced shoppers based on minimum wait cost.

## 🎮 Simulation Controls
| Key / Action | Function |
| :--- | :--- |
| **`SPACE`** | Switch live between **Traditional Mode** and **AI Smart Mode** |
| **`F`** | Trigger a **Flash Sale Wave** (+14 shoppers at once) |
| **`H`** | Toggle the **Crowd Density Heatmap** |
| **`B`** | Run a fair **Seeded Benchmark** (Traditional vs. AI) & generate chart |
| **`Click Cashier`** | Simulate a sudden **Cashier Breakdown / Fix** |
| **`R`** | Reset the simulation |

## 📊 Benchmark Results
![Benchmark Comparison](benchmark_chart.png)

## 🚀 How to Run
```bash
pip install pygame-ce
python mall_chaos_ai.py
