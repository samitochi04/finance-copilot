# Finance Copilot — Product Design System

## 1. Design Philosophy

Finance Copilot should feel like a **professional AI workspace**, not a chatbot.

The design direction is based on these principles:

* **Calm intelligence** — the interface should feel thoughtful, trustworthy, and precise.
* **Minimal complexity** — advanced AI capabilities should appear simple.
* **Human + machine collaboration** — the user should feel like they are working with an expert analyst.
* **Premium productivity tool** — closer to a professional research environment than a consumer app.
* **Content-first design** — the analysis, charts, insights, and reports are the product.

The UI should communicate:

> "A senior financial analyst is working alongside you."

---

# 2. Visual Identity

## Core Feeling

The interface should feel:

* Clean
* Neutral
* Elegant
* Technical
* Reliable
* Quietly powerful

Avoid:

* Excessive gradients
* Bright colors
* Gamified UI
* Heavy shadows
* Dense dashboards
* Too many cards

The interface should create confidence through simplicity.

---

# 3. Color System

## Primary Background

### Canvas

```
#FFFFFF
```

Used for:

* Main application background
* Reports
* Analysis workspace

---

## Secondary Background

### Soft Gray

```
#F7F7F5
```

Used for:

* Side panels
* Tool areas
* Upload zones
* Secondary sections

---

## Elevated Surface

### Card Background

```
#FFFFFF
```

Cards should separate through:

* Border
* Subtle shadow
* Spacing

Not strong contrast.

---

# Text Colors

## Primary Text

```
#0D0D0D
```

Used for:

* Headlines
* Important metrics
* User messages

---

## Secondary Text

```
#6B6B6B
```

Used for:

* Descriptions
* Metadata
* Explanations

---

## Muted Text

```
#8A8A8A
```

Used for:

* Timestamps
* Labels
* Supporting information

---

# Accent Color

Finance Copilot uses a restrained accent system.

Primary accent:

```
#10A37F
```

Used for:

* Active states
* Success indicators
* AI status
* Progress states

Do not overuse.

The interface should remain mostly monochrome.

---

# Semantic Colors

## Success

```
#10A37F
```

Examples:

* Completed analysis steps
* Validated calculations

---

## Warning

```
#D97706
```

Examples:

* Missing financial data
* Uncertainty indicators

---

## Error

```
#DC2626
```

Examples:

* Failed file processing
* Tool failures

---

# 4. Typography

## Font Family

Primary:

```
Inter
```

Fallback:

```
-apple-system
BlinkMacSystemFont
Segoe UI
Roboto
sans-serif
```

Typography should feel:

* Modern
* Neutral
* Professional
* Highly readable

---

# Type Scale

## Large Hero

```
48px
Weight: 600
Line-height: 1.1
```

Usage:

Landing page
Major product statements

Example:

"Your autonomous financial analyst."

---

## Page Heading

```
32px
Weight: 600
Line-height: 1.2
```

Usage:

Report titles
Workspace sections

---

## Section Heading

```
20px
Weight: 600
```

Usage:

Analysis sections

---

## Body

```
16px
Weight: 400
Line-height: 1.6
```

Usage:

AI explanations
Reports
Descriptions

---

## Small Text

```
14px
Weight: 400
```

Usage:

Metadata
File information
Status

---

# 5. Spacing System

Use an 8px spacing grid.

## Base Units

```
4px
8px
12px
16px
24px
32px
48px
64px
96px
```

---

# Layout Principles

## Generous whitespace

Avoid filling every area.

The product should breathe.

Example:

Bad:

```
Card
Card
Card
Card
```

Good:

```
Content

     whitespace

Content
```

---

# 6. Border System

Borders should be subtle.

## Default Border

```
1px solid #E5E5E5
```

Used for:

* Cards
* Inputs
* Panels

---

## Active Border

```
1px solid #10A37F
```

Used for:

* Selected files
* Active tools
* Focus states

---

# 7. Shadow System

Avoid large shadows.

Use soft elevation.

## Small

```
0 1px 2px rgba(0,0,0,0.05)
```

Used for:

* Buttons
* Small cards

---

## Medium

```
0 4px 12px rgba(0,0,0,0.08)
```

Used for:

* Floating panels
* Modals

---

## Large

```
0 12px 32px rgba(0,0,0,0.10)
```

Used rarely:

* Important overlays
* Command menus

---

# 8. Border Radius

Rounded but professional.

## Small

```
6px
```

Buttons
Inputs

---

## Medium

```
12px
```

Cards
Panels

---

## Large

```
20px
```

Large containers
Upload zones

---

## Pill

```
999px
```

Used for:

* Status badges
* Tags

---

# 9. Application Layout

## Main Structure

```
------------------------------------------------

Sidebar          Workspace

                 Conversation
                 
                 Analysis
                 
                 Reports

------------------------------------------------
```

---

# Sidebar

Purpose:

Navigation + project context.

Contains:

* New analysis button
* Projects
* Uploaded documents
* Saved reports

Design:

* Width: 260px
* Background: #F7F7F5
* Minimal separators

---

# Main Workspace

Width:

```
1200px maximum
```

Centered.

Large breathing space.

---

# 10. Core UI Components

# AI Conversation Interface

The chat should not look like a traditional messaging app.

Avoid:

* Bubble-heavy design
* Avatar clutter
* Colored messages

Use:

* Large readable responses
* Clear hierarchy
* Inline artifacts

Example:

```
AI Analysis

Apple operating margin increased
from 29% → 32%.

[View calculation]

[Open chart]

[Read explanation]
```

---

# File Upload Experience

The upload area should feel premium.

Design:

Large empty area.

Example:

```
+--------------------------------+

 Drop financial documents here

 PDF
 XLSX
 CSV
 PPTX

+--------------------------------+
```

Animation:

* Border gently brightens on drag
* File cards smoothly appear

---

# Agent Timeline

A key differentiating feature.

Display the AI workflow:

```
✓ Reading annual report

✓ Extracting financial statements

✓ Generating Python analysis

✓ Running calculations

✓ Creating charts

✓ Writing investment memo
```

Design:

Vertical timeline.

Minimal.

No technical overload.

---

# Explainability Panel

Purpose:

Show how the AI solved the problem.

Example:

```
How I solved this

1.
Analyzed uploaded 10-K

2.
Generated financial calculations

3.
Validated ratios

4.
Created valuation model

5.
Prepared executive summary
```

The user should feel transparency.

---

# Charts

Charts should follow the same philosophy:

* Minimal labels
* No unnecessary grid lines
* Neutral colors
* Clear annotations

Avoid:

* Dashboard overload
* Too many visualizations

Prefer:

One meaningful chart.

---

# 11. Buttons

## Primary Button

Example:

"Analyze Company"

Style:

Background:

```
#0D0D0D
```

Text:

```
#FFFFFF
```

Radius:

```
8px
```

Height:

```
44px
```

---

## Secondary Button

Background:

```
transparent
```

Border:

```
#E5E5E5
```

---

## Ghost Button

Used for:

* Secondary actions
* Navigation

No border.

---

# 12. Inputs

Inputs should feel invisible.

Style:

Background:

```
#FFFFFF
```

Border:

```
#DADADA
```

Height:

```
44px
```

Focus:

* Border becomes accent color
* Very subtle glow

---

# 13. Motion Design

Animations should feel intelligent.

Never flashy.

---

# Global Animation Rules

Duration:

Fast:

```
150ms
```

Normal:

```
250ms
```

Slow:

```
400ms
```

Easing:

```
ease-out
```

---

# Component Animations

## Cards

On appearance:

```
opacity: 0 → 1

translateY:
8px → 0
```

Duration:

250ms

---

## Buttons

Hover:

```
scale:
1 → 1.02
```

Duration:

150ms

---

## AI Thinking State

Avoid spinning loaders.

Use:

```
Analyzing financial statements...
```

with subtle animated dots.

---

## Timeline Progress

Each completed step:

* Fade in
* Slight upward movement
* Checkmark appears smoothly

---

# 14. Responsive Design

## Desktop

Primary experience.

Layout:

* Sidebar
* Workspace
* Analysis panels

---

## Tablet

Collapse sidebar.

Use:

* Drawer navigation

---

## Mobile

Prioritize:

* Conversation
* Upload
* Report viewing

Hide:

* Advanced panels

---

# 15. UX Principles

## Principle 1

Never make the user understand the AI architecture.

The user sees:

"I am analyzing your company."

Not:

"Calling tool router."

---

## Principle 2

Show progress.

Long AI tasks need visibility.

Always communicate:

* What is happening
* Why it matters
* What happens next

---

## Principle 3

Every output should become an artifact.

Examples:

Instead of:

"Here is an answer."

Create:

* Financial report
* Chart
* Valuation model
* Investment memo

---

## Principle 4

Keep complexity behind progressive disclosure.

Simple:

```
Revenue grew 18%.
```

Expandable:

```
Show calculation
```

Expandable:

```
Show generated code
```

---

# 16. Overall Product Experience

The final experience should feel like:

* A professional Bloomberg-style analyst tool
* Combined with an intelligent AI coworker
* Wrapped in a calm modern interface

The user journey:

1. Upload financial documents

2. Tell the AI what to analyze

3. Watch the autonomous workflow

4. Review generated insights

5. Explore charts and calculations

6. Export professional reports

The interface should communicate:

> "The AI is doing complex work, but using it feels effortless."
