// Default script for each buddy. The dashboard (picker.html) edits a copy of these and saves
// your changes to script.js, which the buddy loads after this file.
//   bubble    pops up in the speech bubble when it wakes
//   says      said out loud (and shown in the subtitle bar) when it wakes
//   reminder  bubble when it nags again
//   saysAgain said out loud when it nags again
//   allowed / denied   bubble after you click Allow / Deny on the card
window.BUDDY_DEFAULTS = {
  naughty_kid: {
    name: 'CHOTU',
    bubble: 'oyeee! approve it or buy me snacks!',
    says: 'Oyeee! Approve it... or you have to buy me snacks! Hehehe!',
    reminder: 'still waiting?? double snacks now!',
    saysAgain: "Oyeee! Still waiting? Approve it now... or it's double snacks! Hee hee hee!",
    allowed: 'yayyy! snacks later, okay?',
    denied: 'hmph! no snacks then...',
  },
  gadget_cat: {
    name: 'TINKU',
    bubble: 'hey buddy! approve... or I throw a gadget!',
    says: "Hey buddy! I will throw a gadget... if you won't approve!",
    reminder: 'still no?? here comes the gadget!',
    saysAgain: 'Still not approved? Okay... here comes the gadget!',
    allowed: 'gadget saved for later!',
    denied: 'okay okay, gadget away...',
  },
  silent_cat: {
    name: 'MISHMISH',
    bubble: 'MEOW?!! (approve!!)',
    says: 'Meow? ...ahh! *gulp* ...meowww! (please approve!)',
    reminder: '*gulp* ...meow? (approve!!)',
    saysAgain: '*gulp* ...meow? (still waiting!)',
    allowed: 'purrrr!',
    denied: '*sad meow*',
  },
};
