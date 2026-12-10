import useAdminFile from "../../hooks/useAdminFile";

/* An admin-only image (a PDF page or a question), loaded with the admin token. */
export default function AdminImage({ path, alt, className = "" }) {
  const { url, loading, error } = useAdminFile(path);

  if (loading) {
    return (
      <div className={`admin-image admin-image--placeholder ${className}`} role="status">
        Loading image...
      </div>
    );
  }
  if (error) {
    return <div className={`admin-image admin-image--placeholder ${className}`}>{error}</div>;
  }
  if (!url) return null;
  return <img className={`admin-image ${className}`} src={url} alt={alt} />;
}
