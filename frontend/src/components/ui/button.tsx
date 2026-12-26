import * as React from "react"
import { Slot } from "@radix-ui/react-slot"
import { cva, type VariantProps } from "class-variance-authority"

import { cn } from "@/lib/utils"

const buttonVariants = cva(
  "inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-md text-sm font-semibold disabled:pointer-events-none disabled:text-muted-foreground aria-disabled:pointer-events-none aria-disabled:text-muted-foreground [&_svg]:pointer-events-none [&_svg]:size-4 [&_svg]:shrink-0",
  {
    variants: {
      variant: {
        default: "key key-teal text-primary-foreground",
        destructive: "key key-red text-destructive-foreground",
        outline: "key key-white hover:text-accent-foreground",
        secondary: "key key-white text-secondary-foreground",
        ghost: "disabled:opacity-45 transition-[background-color,color,translate] duration-100 hover:bg-accent hover:text-accent-foreground active:translate-y-px",
        link: "text-primary hover:underline",
      },
      size: {
        default: "min-h-9 px-4 py-1.5 pointer-coarse:min-h-11",
        sm: "key-small min-h-8 px-3 text-xs pointer-coarse:min-h-11",
        lg: "min-h-12 px-6 text-base",
        icon: "h-9 w-9 pointer-coarse:h-11 pointer-coarse:w-11",
      },
    },
    defaultVariants: {
      variant: "default",
      size: "default",
    },
  }
)

interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof buttonVariants> {
  asChild?: boolean
}

const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant, size, asChild = false, ...props }, ref) => {
    const Comp = asChild ? Slot : "button"
    return (
      <Comp
        className={cn(buttonVariants({ variant, size, className }))}
        ref={ref}
        {...props}
      />
    )
  }
)
Button.displayName = "Button"

export { Button, buttonVariants }
