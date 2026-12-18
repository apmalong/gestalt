# Label text takes its line's hue, shifted to text contrast

`gestalt.lines()` draws each End label in its line's hue, shifted in lightness only (darker on a
light Background, lighter on a dark one) until it reaches 4.5:1 against the Background, the WCAG
2.x minimum for body text. A color that already passes is left unchanged. The text is then a
little darker or lighter than its line on purpose.

Wilke (*Fundamentals of Data Visualization*, 2019, ch. 20) recommends a darker shade of the same
hue for text. Sharing the hue groups a name with its line by similarity as well as by Proximity,
which matters most when a name has been moved off its line's end to clear another. Ink for every
name would always be readable but leaves Proximity as the only cue. The line's exact color fails
as text: on light, vermillion (3.9:1), green (3.4:1), purple (3.1:1) and Context gray (3.4:1); on
dark, vermillion (4.3:1) and blue (3.2:1). Lines need only 3:1 (ADR 0001); text needs 4.5:1.

## Consequences

- `check()` gains a rule, label contrast: a text label below 4.5:1 against its Background is a
  Problem.
- Names of lines drawn in Focus follow the same rule: the Focus name in the Highlight's hue, the
  context names in a readable darker (or lighter) gray, with no focus-specific code.
- Line colors that change on hover could not be named, since a name's color is fixed when the
  chart is built; Focus on hover is out of scope (docs/plan.md).
