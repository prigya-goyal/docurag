import type { Citation } from "../types";

// Matches [1] as well as grouped markers like [2, 3]
const MARKER = /(\[\d+(?:\s*,\s*\d+)*\])/g;

export default function AnswerWithCitations({
  text,
  citations,
  onCitationClick,
}: {
  text: string;
  citations: Citation[];
  onCitationClick: (citation: Citation, index: number) => void;
}) {
  // Match by the excerpt number the model used. Messages saved before `index`
  // existed fall back to list position.
  const findCitation = (n: number) =>
    citations.find((c, position) => (c.index ?? position + 1) === n);

  return (
    <p className="whitespace-pre-wrap leading-relaxed">
      {text.split(MARKER).map((part, i) => {
        if (!/^\[\d/.test(part)) return <span key={i}>{part}</span>;

        const numbers = part.slice(1, -1).split(",").map((n) => parseInt(n, 10));
        return numbers.map((n, j) => {
          const citation = findCitation(n);
          if (!citation) return <span key={`${i}-${j}`}>[{n}]</span>;
          return (
            <button
              key={`${i}-${j}`}
              className="citation-mark"
              onClick={() => onCitationClick(citation, n - 1)}
              title={`${citation.filename} · page ${citation.page_number}`}
            >
              {n}
            </button>
          );
        });
      })}
    </p>
  );
}