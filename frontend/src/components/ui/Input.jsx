import { forwardRef } from "react";

// Inputs feel invisible until focused, when the border turns to the accent
// color with a very subtle glow, per the design system.
const Input = forwardRef(function Input({ className = "", ...props }, ref) {
  return (
    <input
      ref={ref}
      className={`h-11 w-full rounded-[8px] border border-field bg-canvas px-3.5 text-[15px] text-ink placeholder:text-muted outline-none transition-all duration-200 focus:border-accent focus:ring-4 focus:ring-accent/10 ${className}`}
      {...props}
    />
  );
});

export default Input;
