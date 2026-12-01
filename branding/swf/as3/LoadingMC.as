package Movieclips
{
   import NinjaSage_fla.bgvalentine_526;
   import flash.display.MovieClip;
   import flash.events.Event;

   // Shinobi Legacy: the loading screen stays transparent for its first 10
   // frames (250 ms at 40 fps). Fast server calls finish before that, so the
   // screen no longer flashes for a frame when a building opens; slow loads
   // still show it. Alpha (not visible) keeps it blocking clicks meanwhile.
   public class LoadingMC extends MovieClip
   {
      public var bg:bgvalentine_526;

      private var waitFrames:int = 10;

      public function LoadingMC()
      {
         super();
         this.x = this.y = 0;
         this.alpha = 0;
         this.addEventListener(Event.ENTER_FRAME, this.onWait);
      }

      private function onWait(param1:Event) : void
      {
         this.waitFrames = this.waitFrames - 1;
         if(this.waitFrames <= 0)
         {
            this.alpha = 1;
            this.removeEventListener(Event.ENTER_FRAME, this.onWait);
         }
      }
   }
}
