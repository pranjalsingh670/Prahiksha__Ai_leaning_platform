const fs = require('fs');
const assert = require('assert');

// Extract the formatting functions directly from static/js/app.js
const appJs = fs.readFileSync('static/js/app.js', 'utf8');

// Mock window and document if needed
const mockWindow = {
    renderMathInElement: null // test fallback path and mock kaTeX separately
};

// Evaluate helper functions from appJs in test scope
const funcCode = `
let window = mockWindow;
` + appJs.slice(
    appJs.indexOf('function formatMathSymbols'),
    appJs.indexOf('chatForm?.addEventListener')
);

const context = { mockWindow, console };
const runInContext = new Function('mockWindow', funcCode + '; return { formatTutorText, inlineFormat, escapeHtml, cleanHtmlEntities, formatMathSymbols, formatMathFallback };');
const { formatTutorText, inlineFormat, escapeHtml, cleanHtmlEntities, formatMathSymbols, formatMathFallback } = runInContext(mockWindow);

console.log("================ RUNNING PRASHIKSHA 1.0 MARKDOWN RENDERING TEST SUITE ================\n");

let passed = 0;
let total = 0;

function runTest(testName, input, assertions) {
    total++;
    console.log(`\n[TEST ${total}] ${testName}`);
    const output = formatTutorText(input);
    try {
        assertions(output, input);
        console.log(`  PASSED`);
        passed++;
    } catch (err) {
        console.error(`  FAILED:`, err.message);
        console.error(`  RAW INPUT:`, input);
        console.error(`  OUTPUT:`, output);
    }
}

// 1. Bold headings with inline explanation (User's specific bug report)
runTest("Problematic inline heading: ### **Representation:** Selecting the features...",
    `### **Representation:** Selecting the features (input variables) the model will observe.`,
    (output) => {
        assert(output.includes('<h3 class="tutor-section-title'), "Must render section title");
        assert(output.includes('<span class="section-text">Representation</span>'), "Title must be clean 'Representation'");
        assert(output.includes('<p>Selecting the features (input variables) the model will observe.</p>'), "Explanation must render as paragraph, NOT inside h3");
        assert(!output.includes('<h3 class="tutor-section-title tone-1"><span class="section-text">Representation:**'), "Must not leak ** into title");
    }
);

// 2. Numbered bold headings with inline explanation
runTest("Numbered inline heading: ### 1. **Representation:** Selecting the features...",
    `### 1. **Representation:** Selecting the features (input variables) the model will observe.`,
    (output) => {
        assert(output.includes('<span class="section-num">1</span>'), "Must extract section number 1");
        assert(output.includes('<span class="section-text">Representation</span>'), "Must extract title 'Representation'");
        assert(output.includes('<p>Selecting the features (input variables) the model will observe.</p>'), "Explanation must follow as paragraph");
    }
);

// 3. Normal headings followed by paragraphs
runTest("Normal heading followed by paragraph",
    `### Core Representation\nSelecting the features the model will observe carefully.`,
    (output) => {
        assert(output.includes('<span class="section-text">Core Representation</span>'), "Must render clean heading");
        assert(output.includes('<p>Selecting the features the model will observe carefully.</p>'), "Must preserve paragraph following heading");
    }
);

// 4. Nested bullet points
runTest("Nested bullet points with indentation",
    `- Main Architecture Layer\n  - Sub-layer: Convolutional Feature Maps\n    - Deep detail: 3x3 kernels with stride 1`,
    (output) => {
        assert(output.includes('<div class="tutor-bullet">Main Architecture Layer</div>'), "Level 0 bullet");
        assert(output.includes('class="tutor-bullet nested-1"'), "Level 1 nested bullet");
        assert(output.includes('class="tutor-bullet nested-2"'), "Level 2 deep nested bullet");
        assert(output.includes('Convolutional Feature Maps'), "Sub-layer preserved");
    }
);

// 5. Mathematical equations (Display and Inline)
runTest("Mathematical equations (LaTeX)",
    `The standard loss function is:\n$$\\mathcal{L} = -\\sum_{i=1}^N y_i \\log(\\hat{y}_i)$$\nwhere $\\hat{y}_i$ is the predicted probability.`,
    (output) => {
        assert(output.includes('class="math-rendered math-block"'), "Must render math display block");
        assert(!output.includes('<div class="math-rendered math-block"><div class="math-rendered math-block">'), "Must not nest math blocks");
        assert(output.includes('class="math-rendered math-inline"'), "Must render inline math");
    }
);

// 6. Code blocks (Python with syntax)
runTest("Fenced code blocks",
    `Here is how to normalize features:\n\`\`\`python\ndef min_max_scale(x):\n    return (x - x.min()) / (x.max() - x.min())\n\`\`\`\nThis bounds values to [0, 1].`,
    (output) => {
        assert(output.includes('<div class="tutor-code-block">'), "Must render code block wrapper");
        assert(output.includes('language-python'), "Must preserve language badge/tag");
        assert(output.includes('min_max_scale'), "Must preserve code contents without loss");
        assert(output.includes('<p>This bounds values to [0, 1].</p>'), "Must render following paragraph");
    }
);

// 7. Markdown Tables
runTest("Markdown tables with comparison rows",
    `| Algorithm | Convergence | Complexity |\n|---|---|---|\n| Gradient Descent | O(1/k) | O(N) |\n| Newton-Raphson | Quadratic | O(N^3) |`,
    (output) => {
        assert(output.includes('<table class="tutor-table">'), "Must render HTML table");
        assert(output.includes('<th>Algorithm</th>'), "Must render headers");
        assert(output.includes('<td>Gradient Descent</td>'), "Must render cells");
        assert(output.includes('<td>Quadratic</td>'), "Must render second row");
    }
);

// 8. HTML Entities and Escaped Characters
runTest("HTML entities handling (&#x20;, &nbsp;, &amp;)",
    `### **Key&#x20;Concept:**&#x20;Understanding bias &amp; variance tradeoffs &nbsp;in production.`,
    (output) => {
        assert(!output.includes('&amp;#x20;'), "Must NEVER double escape &#x20;");
        assert(!output.includes('&#x20;'), "Entity spaces must be normalized to clean spaces");
        assert(output.includes('Understanding bias &amp; variance tradeoffs'), "Ampersand must be clean &amp; without corruption");
        assert(output.includes('<span class="section-text">Key Concept</span>'), "Title must be clean");
    }
);

// 9. Mixed Markdown and Special Characters
runTest("Mixed Markdown: bold, italic, inline code, and subtopics",
    `**Observation:** The model has \`learning_rate = 0.01\` and ***triple emphasis*** with *italic* notes.`,
    (output) => {
        assert(output.includes('class="tutor-subtopic"'), "Must identify subtopic");
        assert(output.includes('<strong>Observation:</strong>'), "Must bold the term");
        assert(output.includes('<code>learning_rate = 0.01</code>'), "Must render inline code");
        assert(output.includes('<strong><em>triple emphasis</em></strong>'), "Must render bold-italic");
        assert(output.includes('<em>italic</em>'), "Must render italic");
    }
);

// 10. Long multi-section lesson
runTest("Long comprehensive lesson with multiple sections and steps",
    `### 1. Introduction
Machine learning enables systems to learn from experience.

### 2. **Feature Engineering:** Creating numerical indicators.
Good features represent the underlying physics or business dynamics.

- Normalization: Scale to standard ranges
- Encoding: Convert categories to vectors

### 3. Training & Validation
Always evaluate on out-of-sample data.`,
    (output) => {
        assert(output.includes('<span class="section-num">1</span>'), "Section 1");
        assert(output.includes('<span class="section-text">Introduction</span>'), "Intro title");
        assert(output.includes('<span class="section-num">2</span>'), "Section 2");
        assert(output.includes('<span class="section-text">Feature Engineering</span>'), "Feature Engineering title");
        assert(output.includes('<p>Creating numerical indicators.</p>'), "Explanation following section 2");
        assert(output.includes('<p>Good features represent the underlying physics or business dynamics.</p>'), "Subsequent paragraph");
        assert(output.includes('<span class="section-num">3</span>'), "Section 3");
    }
);

console.log(`\n================ TEST SUMMARY: ${passed}/${total} PASSED (${Math.round((passed/total)*100)}%) ================`);
if (passed === total) {
    console.log("ALL TESTS PASSED PERFECTLY!");
} else {
    process.exit(1);
}
