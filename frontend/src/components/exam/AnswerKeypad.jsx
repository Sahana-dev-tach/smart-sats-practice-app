import { Delete } from "lucide-react";

const KEYS = ["7", "8", "9", "4", "5", "6", "1", "2", "3", ".", "0", "/"];
const KEY_NAMES = { ".": "decimal point", "/": "fraction line" };

/* Big buttons for tablets and phones. Typing on a keyboard works too. */
export default function AnswerKeypad({ onKey, onDelete, disabled }) {
  return (
    <div className="keypad" role="group" aria-label="Number keypad">
      {KEYS.map((key) => (
        <button
          key={key}
          type="button"
          className="keypad__key"
          aria-label={KEY_NAMES[key] || key}
          onClick={() => onKey(key)}
          disabled={disabled}
        >
          {key}
        </button>
      ))}
      <button type="button" className="keypad__key keypad__key--wide" onClick={onDelete} disabled={disabled}>
        <Delete size={24} aria-hidden="true" />
        Delete
      </button>
    </div>
  );
}
