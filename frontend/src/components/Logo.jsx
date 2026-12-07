import { Mark, Wordmark } from "./landing/shared";

// The Txtit logo: the owner's T mark (vermilion) + "Txtit" in Geist semibold.
// Default size is the app sidebar; `small` is the mobile top bar; `compact` is the mark alone.
export const Logo = ({ compact = false, small = false }) => {
  if (compact)
    return (
      <span data-testid="brand-logo" className="inline-flex">
        <Mark size={22} />
      </span>
    );
  return (
    <span data-testid="brand-logo" className="inline-flex">
      <Wordmark size={small ? 18 : 22} />
    </span>
  );
};
