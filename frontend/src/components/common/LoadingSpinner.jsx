import { LoaderCircle } from "lucide-react";

export default function LoadingSpinner({ message = "Loading..." }) {
  return (
    <div className="loading" role="status">
      <LoaderCircle className="loading__spinner" size={40} aria-hidden="true" />
      {message}
    </div>
  );
}
