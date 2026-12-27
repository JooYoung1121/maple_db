export default function CatalogLoading() {
  return (
    <div role="status" className="pixel-panel divide-y divide-edge/50">
      <span className="sr-only">도감 정보를 불러오는 중입니다.</span>
      {[0, 1, 2].map((row) => (
        <div key={row} aria-hidden="true" className="flex items-center gap-3 p-3 motion-safe:animate-pulse">
          <div className="size-12 bg-edge/25" />
          <div className="flex-1 space-y-2">
            <div className="h-3 w-1/3 bg-edge/40" />
            <div className="h-2 w-2/3 bg-edge/25" />
          </div>
        </div>
      ))}
    </div>
  );
}
