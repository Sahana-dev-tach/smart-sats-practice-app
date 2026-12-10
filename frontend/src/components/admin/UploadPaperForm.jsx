import { useState } from "react";
import { Upload } from "lucide-react";
import { getAdminErrorMessage, uploadPaper } from "../../services/api";

const MAX_FILE_SIZE = 10 * 1024 * 1024; // the backend's limit

/*
  Upload a past paper PDF. The backend extracts candidate questions, all
  "pending review": nothing is verified or published by uploading.
*/
export default function UploadPaperForm({ onUploaded, onCancel }) {
  const [title, setTitle] = useState("");
  const [subject, setSubject] = useState("Maths");
  const [year, setYear] = useState(String(new Date().getFullYear()));
  const [paperNumber, setPaperNumber] = useState("1");
  const [file, setFile] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState("");

  const fileProblem =
    file && !file.name.toLowerCase().endsWith(".pdf")
      ? "Choose a PDF file."
      : file && file.size > MAX_FILE_SIZE
        ? "The PDF must not be larger than 10 MB."
        : "";
  const isValid = title.trim() && subject.trim() && Number(year) > 0 && Number(paperNumber) > 0 && file && !fileProblem;

  async function submit(event) {
    event.preventDefault();
    if (!isValid) return;
    setUploading(true);
    setError("");
    try {
      const result = await uploadPaper({ title: title.trim(), subject: subject.trim(), year, paperNumber, file });
      onUploaded(result);
    } catch (uploadError) {
      setError(getAdminErrorMessage(uploadError));
      setUploading(false);
    }
  }

  return (
    <form className="admin-card admin-form" onSubmit={submit} aria-label="Upload a paper">
      <h2>Upload a paper</h2>
      <div className="admin-form__row">
        <label className="admin-field admin-field--wide">
          <span>Title</span>
          <input value={title} maxLength={200} onChange={(e) => setTitle(e.target.value)} required />
        </label>
        <label className="admin-field admin-field--small">
          <span>Subject</span>
          <input value={subject} maxLength={50} onChange={(e) => setSubject(e.target.value)} required />
        </label>
        <label className="admin-field admin-field--small">
          <span>Year</span>
          <input type="number" min={1} value={year} onChange={(e) => setYear(e.target.value)} required />
        </label>
        <label className="admin-field admin-field--small">
          <span>Paper number</span>
          <input type="number" min={1} value={paperNumber} onChange={(e) => setPaperNumber(e.target.value)} required />
        </label>
      </div>
      <label className="admin-field">
        <span>PDF file (up to 10 MB)</span>
        <input type="file" accept="application/pdf,.pdf" onChange={(e) => setFile(e.target.files?.[0] || null)} required />
      </label>
      {fileProblem && <p className="admin-error-text">{fileProblem}</p>}
      {error && (
        <p className="admin-error-text" role="alert">
          {error}
        </p>
      )}
      <div className="row">
        <button type="submit" className="button button--primary" disabled={!isValid || uploading}>
          <Upload size={16} aria-hidden="true" />
          {uploading ? "Reading the paper..." : "Upload and extract questions"}
        </button>
        <button type="button" className="button button--ghost" onClick={onCancel} disabled={uploading}>
          Cancel
        </button>
      </div>
    </form>
  );
}
