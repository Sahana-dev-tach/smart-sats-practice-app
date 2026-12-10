import { formatPercentage } from "../../utils/format";

/* "8 Dec" */
function shortDate(isoDate) {
  return new Date(isoDate).toLocaleDateString("en-GB", { day: "numeric", month: "short" });
}

/*
  Official scores of recent papers as bars, oldest on the left.
  Hover or tab to a bar to see the paper, date and score. The paper list
  below the chart shows the same numbers as text.
*/
export default function ScoreChart({ history }) {
  const oldestFirst = [...history].reverse();
  const latest = oldestFirst[oldestFirst.length - 1];

  return (
    <figure className="score-chart" aria-labelledby="score-chart-title">
      <figcaption id="score-chart-title" className="visually-hidden">
        Your scores on your last {oldestFirst.length} papers, oldest first
      </figcaption>

      <div className="score-chart__plot">
        {[100, 50, 0].map((line) => (
          <div key={line} className="score-chart__gridline" style={{ bottom: `${line}%` }}>
            <span className="score-chart__axis-label">{line}%</span>
          </div>
        ))}

        <ol className="score-chart__bars">
          {oldestFirst.map((result) => {
            const description = `${result.paper_title}, ${shortDate(result.completed_at)}: ${formatPercentage(
              result.percentage
            )}${result.marking_complete ? "" : " so far"}`;

            return (
              <li key={result.session_id} className="score-chart__slot" tabIndex={0} aria-label={description}>
                {result === latest && (
                  <span className="score-chart__value" style={{ bottom: `${result.percentage}%` }}>
                    {formatPercentage(result.percentage)}
                  </span>
                )}
                <span className="score-chart__bar" style={{ height: `${result.percentage}%` }} />
                <span className="score-chart__tooltip" aria-hidden="true">
                  {description}
                </span>
              </li>
            );
          })}
        </ol>
      </div>

      <ol className="score-chart__dates" aria-hidden="true">
        {oldestFirst.map((result) => (
          <li key={result.session_id}>{shortDate(result.completed_at)}</li>
        ))}
      </ol>
    </figure>
  );
}
