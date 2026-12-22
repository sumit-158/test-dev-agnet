interface AccessDeniedProps {
  message: string;
}

export function AccessDenied({ message }: AccessDeniedProps) {
  return (
    <section className="p-8">
      <h1 className="mb-2 text-2xl font-semibold">No access</h1>
      <p>{message}</p>
    </section>
  );
}
