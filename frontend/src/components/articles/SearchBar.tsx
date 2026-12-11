
import { Search, X } from "lucide-react";

interface SearchBarProps {
  value: string;
  onChange: (value: string) => void;
}

export default function SearchBar({
  value,
  onChange
}: SearchBarProps) {
  return (
    <div className="search-bar">

      <Search size={20} className="search-icon" />

      <input
        type="search"
        placeholder="Поиск по заголовкам и описанию новостей..."
        value={value}
        onChange={(event) => onChange(event.target.value)}
      />

      {value && (
        <button
          type="button"
          className="search-clear"
          onClick={() => onChange("")}
          aria-label="Очистить поиск"
        >
          <X size={18} />
        </button>
      )}

    </div>
  );
}
