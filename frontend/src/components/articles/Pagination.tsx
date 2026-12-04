
import { ChevronLeft, ChevronRight } from "lucide-react";

interface PaginationProps {
  page: number;
  totalPages: number;
  onPageChange: (page: number) => void;
}

export default function Pagination({
  page,
  totalPages,
  onPageChange
}: PaginationProps) {

  if (totalPages <= 1) {
    return null;
  }

  return (
    <div className="pagination">

      <button
        type="button"
        disabled={page <= 1}
        onClick={() => onPageChange(page - 1)}
      >
        <ChevronLeft size={18} />
        Назад
      </button>

      <span>
        Страница {page} из {totalPages}
      </span>

      <button
        type="button"
        disabled={page >= totalPages}
        onClick={() => onPageChange(page + 1)}
      >
        Далее
        <ChevronRight size={18} />
      </button>

    </div>
  );
}
