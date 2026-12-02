import { cn } from "@/lib/utils";
import { cva, VariantProps } from "class-variance-authority";

const logoVariants = cva(
  "font-serif inline-flex items-center gap-2 font-bold tracking-tight",
  {
    variants: {
      size: {
        default: "text-2xl md:text-4xl",
        sm: "text-base md:text-lg",
        md: "text-2xl md:text-3xl",
        lg: "text-[2.75rem] md:text-[4.25rem]",
        button: "text-[18px] md:text-[20px]",
      },
      color: {
        default: "text-slate-900",
        white: "text-white",
      },
    },
    defaultVariants: {
      size: "default",
      color: "default",
    },
  }
);

interface LogoProps extends VariantProps<typeof logoVariants> {
  className?: string;
  short?: boolean;
  link?: boolean;
  showMark?: boolean;
}

export function Logo({
  size,
  color,
  className,
  short,
  link,
  showMark = !short,
}: LogoProps) {
  return (
    <span
      className={cn(
        link ? "hover:text-slate-700 transition-colors duration-200" : "",
        logoVariants({ size, color, className })
      )}
    >
      {showMark ? (
        <svg
          aria-hidden="true"
          viewBox="0 0 28 28"
          className="h-[0.85em] w-[0.85em] shrink-0"
          fill="none"
        >
          <circle
            cx="6"
            cy="7"
            r="3.2"
            stroke="currentColor"
            strokeWidth="2.1"
          />
          <circle
            cx="6"
            cy="21"
            r="3.2"
            stroke="currentColor"
            strokeWidth="2.1"
          />
          <circle cx="22" cy="14" r="3.6" fill="currentColor" />
          <path
            d="M9.2 8.4L18.2 12.4M9.2 19.6L18.2 15.6"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
          />
        </svg>
      ) : null}
      <span>{short ? "CT" : "CausalTwin"}</span>
    </span>
  );
}
