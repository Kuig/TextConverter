---
name: textconverter-slides
description: Write a slide deck as a Markdown file that TextConverter turns into a PowerPoint (.pptx) presentation. Use when the user asks for slides, a deck or a presentation to convert with TextConverter, or for Markdown meant to become PowerPoint through TextConverter.
---

# Slides in Markdown for TextConverter

TextConverter converts a Markdown file into a 16:9 PowerPoint presentation: headings make sections and slides, the text under a heading fills the slide, footnotes become speaker notes. This skill describes the Markdown it reads that way. It is not Marp, Slidev or reveal.js Markdown: follow the rules below, not those tools' conventions.

## Workflow

1. Write the deck as a `.md` file (UTF-8), following the format below.
2. Convert it:
   - With a shell where TextConverter is installed: `textconverter convert deck.md deck.pptx`.
   - Otherwise, tell the user to right-click the file in Explorer and choose **Convert with TextConverter... > PowerPoint**, which writes `deck_converted.pptx` next to it.
3. Image paths are relative to the folder of the `.md` file, so keep the images next to it or in a subfolder.

## Structure

- `## Title` starts a slide. Use level 2 headings for every slide.
- `# Name` starts a PowerPoint section: the slides after it are grouped under that name. A level 1 heading followed directly by a `##` heading makes no slide of its own.
- Level 3 and deeper headings also start a slide, but its title shows a `#` per extra level (`### Detail` gives the title `# Detail`). Do not use them for slides.
- Do not separate slides with `---`: the headings do it. A `---` line is ignored, and right under a line of text it turns that line into a heading.
- Do not put text before the first heading: it becomes a slide without a title.
- **Title slide**: make the first slide `## Deck title` followed by one short line (80 characters at most, no line break), the subtitle. It gets the centered title layout. A `# Deck title` heading followed by one or two paragraphs gives a title slide too, and also opens a section of that name.
- **Front matter**: an optional YAML block at the very top sets the file's properties, not a slide. Only `title`, `author` and `date` (as `YYYY-MM-DD`) are read.

```markdown
---
title: "Quarterly Review"
author: "Data Team"
date: "2026-12-04"
---
```

## What a slide can hold

- Paragraphs, with **bold**, *italic*, ~~strikethrough~~, `inline code` and [links](https://example.com).
- Bulleted and numbered lists, nested by indenting (two to four spaces). Task items `- [ ]` and `- [x]` show as ☐ and ☑.
- Fenced code blocks, written in a monospaced font, one slide line per code line.
- Formulas: `$...$` inline and `$$...$$` on their own lines become native PowerPoint equations; a formula PowerPoint cannot express stays as LaTeX text.
- Tables in GFM pipe syntax, with a header row. A caption goes on its own paragraph **right before** the table: `Table: Revenue by region`.
- Images (see below), with an optional caption on its own paragraph **right after** the image: `Figure: Sales in 2026`.
- Text boxes (see below).

Within a slide, the order is fixed: the text first (paragraphs, lists, code, formulas, captions), then the tables, then the text boxes without a position. Images without a position go to a column on the right (40% of the width). Writing a table between two paragraphs does not keep it there: put the text you want after the table on its own slide.

**Keep slides short.** Text that does not fit is shrunk, down to half size. Aim for about six bullets, or one table, per slide; split a crowded slide in two rather than filling it.

## Speaker notes

Footnotes become the slide's speaker notes. Put the marker `[^1]` in the slide's title or text, and the definition anywhere in the file (the end is clearest):

```markdown
## What went well

- Churn down to 3.1%[^1]

[^1]: Measured on paying accounts only.
```

Number the notes `[^1]`, `[^2]`, ... across the whole file, each marker with its definition. For a note of several lines, end each line but the last with two spaces and indent the following lines by four spaces.

## Images

An image in a paragraph of its own goes to the picture column on the right, scaled to fit, and the text narrows to leave room:

```markdown
![Sales chart](images/sales.png)
```

To place it yourself, write a frame comment **right after** the closing parenthesis, with no space: the position and size as whole percentages of the slide (`x` and `y` from the top left corner, `w` and `h` the width and height). All four are needed. The picture keeps its proportions and is centered in that frame; text on its left stops before it.

```markdown
![Sales chart](images/sales.png)<!--Picture (x 55%, y 20%, w 40%, h 60%)-->
```

PNG, JPEG, GIF, BMP and TIFF are used as they are; WebP and other formats Pillow reads are converted. SVG is not supported: the slide shows the alt text in brackets instead. Prefer local files to URLs.

## Text boxes

A block quote whose first line is a `Text box (...)` frame becomes a text box at that place. The fields are the same percentages as an image's frame, plus an optional font size; leave an empty `>` line after the frame line. The box can hold paragraphs, lists and tables.

```markdown
> Text box (x 60%, y 25%, w 35%, h 30%, font 18pt)
>
> **Budget**
>
> 1.2 M€ approved
```

A placed text box does not narrow the slide's text: put it where the text is not (beside short bullets, or low on the slide). Without all of `x`, `y`, `w` and `h`, and for an ordinary block quote, the box goes under the slide's text instead.

## Complete example

```markdown
---
title: "Quarterly Review"
author: "Data Team"
date: "2026-12-04"
---

## Quarterly Review

Results, risks and next steps for Q4

# Results

## What went well

- Revenue up **12%** over Q3
- Two new markets opened
  - Spain
  - Portugal
- Churn down to *3.1%*[^1]

## Numbers by region

Table: Revenue by region, in thousands of euros

| Region | Q3 | Q4 |
|--------|---:|---:|
| North  | 410 | 455 |
| South  | 290 | 342 |

# Next steps

## Plan for Q1

1. Hire two engineers
2. Ship the mobile app
3. Review pricing

> Text box (x 60%, y 25%, w 35%, h 30%, font 18pt)
>
> **Budget**
>
> 1.2 M€ approved

## Growth model

Revenue grows as

$$R(t) = R_0 \, e^{g t}$$

with $g$ the monthly growth rate.[^2]

[^1]: Measured on paying accounts only.
[^2]: Say that g is fitted on the last six months.
```

This gives five slides: a title slide, then "What went well" and "Numbers by region" in the section "Results", then "Plan for Q1" and "Growth model" in the section "Next steps", two of them with speaker notes.

## Checklist

- Every slide starts with `##`; `#` only names sections; no `---` separators.
- The first slide is a title and one short subtitle line.
- About six bullets or one table per slide.
- Speaker notes as `[^n]` footnotes, each with its definition.
- Image paths relative to the `.md` file; frames and text box positions in whole percentages.
