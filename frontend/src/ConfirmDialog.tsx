import { useEffect, useId, useRef } from 'react'
import { FocusStage, HoldButton } from './ui'

/** Modal confirmation shared by destructive-ish actions (remove from
 * watchlist, log out). Escape or a scrim click cancels; the Continue
 * button is a hold so a stray tap or Enter can't confirm a dialog the
 * user hasn't read, and Cancel gets initial focus. */
export default function ConfirmDialog({
  title,
  children,
  onContinue,
  onCancel,
}: {
  title: string
  children: React.ReactNode
  onContinue: () => void
  onCancel: () => void
}) {
  // cancel is the safe pick, so it takes the first focus
  const cancelRef = useRef<HTMLButtonElement>(null)
  const titleId = useId()
  const descId = useId()

  // focus cancel on open, and close on escape
  useEffect(() => {
    cancelRef.current?.focus()
    function onKey(e: KeyboardEvent) {
      if (e.key === 'Escape') onCancel()
    }
    document.addEventListener('keydown', onKey)
    return () => document.removeEventListener('keydown', onKey)
  }, [onCancel])

  return (
    <>
      {/* dims and blurs the page behind the dialog */}
      <FocusStage target={null} active />
      <div
        className="fixed inset-0 z-50 flex items-center justify-center bg-scrim p-4"
        onMouseDown={(e) => e.target === e.currentTarget && onCancel()}
      >
        <div
          role="alertdialog"
          aria-modal="true"
          aria-labelledby={titleId}
          aria-describedby={descId}
          className="pop-in w-full max-w-sm rounded-xl bg-card p-6 shadow-xl shadow-scrim"
        >
          <h2 id={titleId} className="font-semibold text-lg mb-1.5">
            {title}
          </h2>
          <p id={descId} className="text-sm text-ink-mute mb-5 leading-relaxed">
            {children}
          </p>
          {/* the buttons: cancel on the left, the hold to continue on the right */}
          <div className="flex gap-2 justify-end">
            <button
              type="button"
              ref={cancelRef}
              onClick={onCancel}
              className="rounded-lg bg-card-2 hover:bg-edge px-4 py-2
                         pointer-coarse:py-3 text-sm font-semibold cursor-pointer
                         transition-colors duration-150"
            >
              Cancel
            </button>
            {/* hold to continue, the red fill grows while held */}
            <HoldButton
              label="Hold to continue"
              onConfirm={onContinue}
              className="rounded-lg bg-card-2 hover:bg-edge px-4 py-2
                         pointer-coarse:py-3 text-sm font-semibold cursor-pointer
                         transition-colors duration-150"
            >
              Continue
            </HoldButton>
          </div>
        </div>
      </div>
    </>
  )
}
