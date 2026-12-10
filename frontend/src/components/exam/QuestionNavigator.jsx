/* Numbered bubbles to jump to any question. Answered ones are filled in. */
export default function QuestionNavigator({ questions, currentIndex, isAnswered, onSelect }) {
  return (
    <nav aria-label="Questions">
      <ol className="question-nav">
        {questions.map((question, index) => {
          const answered = isAnswered(question.id);
          const classes = ["question-nav__item"];
          if (answered) classes.push("question-nav__item--answered");
          if (index === currentIndex) classes.push("question-nav__item--current");

          return (
            <li key={question.id}>
              <button
                type="button"
                className={classes.join(" ")}
                aria-label={`Question ${question.question_number}${answered ? ", answered" : ""}`}
                aria-current={index === currentIndex ? "step" : undefined}
                onClick={() => onSelect(index)}
              >
                {question.question_number}
              </button>
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
