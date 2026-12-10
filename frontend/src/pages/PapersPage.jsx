import { useState } from "react";
import { useNavigate } from "react-router-dom";
import ErrorMessage from "../components/common/ErrorMessage";
import LoadingSpinner from "../components/common/LoadingSpinner";
import Mascot from "../components/common/Mascot";
import PaperCard from "../components/papers/PaperCard";
import StartPaperPanel from "../components/papers/StartPaperPanel";
import useApiData from "../hooks/useApiData";
import useStudent from "../hooks/useStudent";
import { loadPaperChoices } from "../services/papers";

/* Pick a published paper, choose timed or untimed, and start it. */
export default function PapersPage() {
  const { student } = useStudent();
  const navigate = useNavigate();
  const { data: papers, loading, error, reload } = useApiData(() => loadPaperChoices(student.id), [student.id]);
  const [chosenPaper, setChosenPaper] = useState(null);

  return (
    <div className="stack">
      <section className="row">
        <Mascot size={80} />
        <div>
          <h1 style={{ margin: 0 }}>Choose a maths paper</h1>
          <p style={{ margin: 0 }}>Pick a paper, then choose whether to race the clock.</p>
        </div>
      </section>

      {loading && <LoadingSpinner message="Finding your papers..." />}
      {error && <ErrorMessage message={error} onRetry={reload} />}

      {/* While choosing how to practise, only the chosen paper is shown. */}
      {chosenPaper && (
        <StartPaperPanel
          key={chosenPaper.paper_id}
          paper={chosenPaper}
          studentId={student.id}
          onStarted={(session) => navigate(`/exam/${session.id}`)}
          onCancel={() => setChosenPaper(null)}
          onConflict={reload}
        />
      )}

      {!chosenPaper && papers && papers.length === 0 && (
        <div className="card row pop-in">
          <Mascot size={72} />
          <p style={{ margin: 0 }}>There are no papers ready yet. Ask your teacher or parent to publish one.</p>
        </div>
      )}

      {!chosenPaper && papers && papers.length > 0 && (
        <section className="grid">
          {papers.map((paper, index) => (
            <PaperCard key={paper.paper_id} paper={paper} colourIndex={index} onStart={setChosenPaper} />
          ))}
        </section>
      )}
    </div>
  );
}
