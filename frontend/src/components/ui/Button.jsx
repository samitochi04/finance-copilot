import { motion } from "framer-motion";

// Variants map to the design system: primary (near black), secondary (bordered),
// ghost (no border). Motion adds the subtle 1.02 hover scale.
const styles = {
  primary: "bg-ink text-white hover:bg-black",
  secondary: "bg-transparent text-ink border border-line hover:bg-soft",
  ghost: "bg-transparent text-secondary hover:text-ink hover:bg-soft",
  accent: "bg-accent text-white hover:brightness-105",
};

export default function Button({
  children,
  variant = "primary",
  className = "",
  disabled,
  ...props
}) {
  return (
    <motion.button
      whileHover={disabled ? {} : { scale: 1.02 }}
      whileTap={disabled ? {} : { scale: 0.99 }}
      transition={{ duration: 0.15, ease: "easeOut" }}
      disabled={disabled}
      className={`inline-flex h-11 items-center justify-center gap-2 rounded-[8px] px-4 text-[14px] font-500 transition-colors disabled:opacity-40 disabled:cursor-not-allowed ${styles[variant]} ${className}`}
      style={{ fontWeight: 500 }}
      {...props}
    >
      {children}
    </motion.button>
  );
}
