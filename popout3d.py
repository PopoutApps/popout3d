#! /usr/bin/python3
# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Chris Rogers

'''
--------------------------------------------------------------------------------
GNU GENERAL PUBLIC LICENSE GPLv3

  This program is free software: you can redistribute it and/or modify
  it under the terms of the GNU General Public License as published by
  the Free Software Foundation, either version 3 of the License, or
  (at your option) any later version.

  This program is distributed in the hope that it will be useful,
  but WITHOUT ANY WARRANTY; without even the implied warranty of
  MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
  GNU General Public License for more details.

  You should have a copy of the GNU General Public License
  in /usr/share/common-licenses/GPL-3. If not,
  see <http://www.gnu.org/licenses/>.

--------------------------------------------------------------------------------
'''
test = False

import sys, os, shutil, shlex, glob, subprocess, threading, warnings

# import warnings to suppress GTK deprecation warnings
warnings.filterwarnings('ignore', category=DeprecationWarning)

import gettext # No need to try as always present.

try:
  from PIL import Image, ImageOps, __version__, ImageChops
except ImportError:
  sys.exit('Failed to import PIL')

try:
  from PIL.ExifTags import TAGS
except ImportError:
  sys.exit('Failed to import TAGS')

try:
  import gi
except ImportError:
  sys.exit('Failed to import gi')

try:
  gi.require_version('Gtk', '4.0')
except ValueError:
  sys.exit(f'gi wrong version: {gi.__version__}')

from gi.repository import Gtk, GdkPixbuf, Gio, GLib, Gdk #1.7 Gdk for [ESC]

try:
  import locale
except ImportError:
  print('Cannot import locale')

try:
  import webbrowser
except ImportError:
  print('Cannot import webbrowser')

#-------------------------------------------------------------------------------
# Process global variables and set default values
version = '1.7.00'              # formatted for About
firstrun = True

viewDim = 'All'                 # which sort of images to show
viewType = 'ASCNP'              # which type of 3D images to show
viewlist = []                   # list of images to view
viewind = 0                     # index of image to view
pairlist = []                   # list of pairs to process
infotext = ''                   # text for info panel

blankfile = 'blank.png'         # grey image to display when one is missing.
#diagramfile = 'blank.png'       # diagram of how to aim camera
diagramfile = 'diagram.png'     # diagram of how to aim camera

#settingsfile = ''               # settings file [Snap]           >>>>>
settingsfile = 'popout3d.dat'   # settings file [RPM] tested [AppImage]

logofile = 'com.github.PopoutApps.popout3d'  # Musn't have .png OK for RPM

myfile = ''                      # current file
myext = ''                       # current extension
# myfold mustn't be defined
scope = 'Folder'                 # whether dealing with file set or folder

formatcode = 'A'                 # first letter of format
stylecode = 'N'                  # first letter of style

okformat = ['A','S','C']         # Anaglyph/Side-by-Side/Crossover
okstyle  = ['N','P']             # Normal/Popout
okchar = ['0','1','2','3','4','5','6','7','8','9','L','R'] #last char in 2D filename
okext  = ['jpg','JPG','jpeg','JPEG','png','PNG','tif','TIF','tiff','TIFF']
tifext  = ['tif','TIF','tiff','TIFF']
retainchar = '-'                 # character for joining name for aligned 2D images
retain = False                   # whether to save aligned L and R images
ratio = 100                      # ratio for future use
urlForum = 'https://popout3d.proboards.com/'
environment = ''                 # environment in which the app is running
snap_path = ''                   # Find Snap package data directory
homefold = ''                    # initial location for looking for photographs.
configfold = ''                  # the Config file.
workfold = ''                    # temporary images
programfold = ''                 # additional program parts
localefold = ''                  # localisation files
stop_event = threading.Event()   # for align_image_stack process
state = 'Selection'              # start with file/folder reset state
deleteOK = True                  # whether deletion is currently permitted
undoing = False                  # for button switching
oldviewDim = viewDim             # keep viewDim if Create switches to Triptych

#44 environment added and all revised ---------------------------------------
if 'SNAP' in os.environ:
  environment = 'Snap'
elif os.environ.get('container') == 'flatpak':
  environment = 'Flatpak'
elif os.environ.get('_') == '/usr/bin/popout3d':
  environment = 'RPM'
else:
  environment = 'Terminal'

# Most environment variables aren't any good
#  gettext will add {language}/LC_MESSAGES to locale

# (RPM and AppImage set logofile, Snap didn't) out-of-date
if environment == 'Terminal':
  homefold    = os.getenv('HOME')
  workfold    = os.getenv('XDG_RUNTIME_DIR') + '/popout3d'
  configfold  = homefold  + '/git/testdirs/home/.config'
  #programfold = homefold + '/git/testdirs/usr/share/popout3d' NBG
  programfold = homefold  + '/git/testdirs/usr/share/popout3d'
  localefold  = homefold  + '/git/testdirs/usr/share/locale'
  #logofile = 'popout3d'

elif environment == 'RPM':
  homefold     = os.getenv('HOME')
  workfold     = os.getenv('XDG_RUNTIME_DIR') + '/popout3d'
  configfold   = homefold + '/.config/popout3d'  # as XDG_CONFIG_HOME is None
  programfold  = '/usr/share/popout3d'            # as XDG_DATA_HOME is None
  localefold   = '/usr/share/locale'              # as XDG_DATA_HOME is None

elif environment == 'Flatpak':
  homefold     = os.getenv('HOME')
  workfold     = os.getenv('XDG_RUNTIME_DIR') + '/popout3d'
  configfold   = os.getenv('XDG_CONFIG_HOME')
  programfold  = '/app/share/popout3d'
  localefold   = '/app/share/locale'
  #logofile = 'popout3d' #AppImage

elif environment == 'Snap': #FROM SNAPFILE
  homefold     = os.getenv('SNAP_REAL_HOME')
  workfold     = os.getenv('XDG_RUNTIME_DIR') + '/popout3d'
  configfold   = os.getenv('XDG_CONFIG_HOME')
  snap_path    = os.getenv('SNAP', '/')  # Default to '/' when not running in Snap
  programfold  = os.path.join(snap_path, 'usr/share/popout3d') #OK
  localefold   = os.path.join(snap_path, 'usr/share/locale')    #OK
else:
  sys.exit('Cannot work out environment: ', environment)

try:
  os.makedirs(configfold, exist_ok=True)
except:
  print('It was not possible to create configfold')

try:
  os.makedirs(workfold, exist_ok=True)
except:
  print('It was not possible to create workfold')

homefold    = homefold + '/'
workfold    = workfold + '/'
configfold  = configfold +'/'
programfold = programfold + '/'
localefold  = localefold + '/'

if test:
  x = os.path.expanduser('~/.config/'); print('>>>',x,'<<<')
  print('------------------------------------------------------')
  print('Environment:\t', environment)
  print('HOME\t\t', os.getenv('HOME'), os.getenv('SNAP_REAL_HOME'))
  print('CONFIG\t\t', os.getenv('XDG_CONFIG_HOME'))
  print('RUNTIME\t\t', os.getenv('XDG_RUNTIME_DIR'))
  print('DATA\t\t', os.getenv('XDG_DATA_HOME'))
  print('')
  print('homefold:\t', homefold)
  print('configfold:\t', configfold)
  print('workfold:\t', workfold)
  print('programfold:\t', programfold)
  print('localefold:\t', localefold)
  print('------------------------------------------------------')
  #TEST = os.getenv('SNAP_USER_COMMON'); print(TEST)
  x = os.path.expanduser('~/.config/'); print(x)

#locale-------------------------------------------------------------------------
locale.setlocale(locale.LC_ALL, '')
language = locale.getlocale()[0] #; language ='es' # for testing
lang = gettext.translation('popout3d', localedir=localefold, languages=[language], fallback=True)
_ = lang.gettext

# Help pages -------------------------------------------------------------------

helpPage = []

# Basics -----------------------------------------------------------------------
helpPage.append(_('''You need two photos of a stationary subject. Take one, then move the camera about 60mm to the right but pointing at the same part of the subject and take another. Copy them to your computer, then rename them so that they have the same name, but with an L at the end of the left-hand one and an R at the end of the right-hand one. For example photoL.jpg and photoR.jpg.

Open Popout3D and select one of these photos with Open>File. Click [Queue] to see what 3D image will be created. The button label will change to [Create], click it to start creating the 3D image. When it is ready it will appear automatically. This may take about half a minute.
To return to showing all the files shown by File/Folder selection, click [Show All].

You will need 3D glasses to see anaglyph images. For Side-by-Side images you will need a headset into which you can put your mobile phone, some people can see the 3D image without them.

Popout3D Forum: https://popout3d.proboards.com'''))

# Suitable original photos -----------------------------------------------------
helpPage.append(_('''Choose a stationary subject. Take one photo, then move the camera about 60mm to the right, point it at the same part of the subject, and take another. Always take them in sequence from left to right, so you don't get them mixed up. It's best to copy your original photos onto your computer to process them. Rename them so that they both have the same name, but with an L at the end of the left-hand one and an R at the end of the right-hand one. For example photoL.jpg and photoR.jpg. If you find it difficult to get the camera position right, you can take 3 or more photos at different separations. Name them in order from left to right in numerical order, for example photo1.jpg, photo2.jpg and photo3.jpg.

Each set of images (all those intended for the same 3D image) must be the same image file type with the same file extension, for example .jpg, .png or .tiff. They must have exactly the same height and width in pixels.

Movement
Stationary subjects like buildings or scenery give good results. Pictures of people too, provided they can keep still between photos. Subjects like trees and water may work in the right circumstances, for example if there isn't too much wind, and the water is placid. Moving vehicles, people or animals, trees moving in the wind, or fast-flowing water like a waterfall or waves won't work.

Quality of Effect
A picture with things at varying distances results in a convincing effect. Distant scenery won't work well, as there is little perspective effect anyway. Close-ups of subjects can give startling results.

Cropping images
For Anaglyph 3D it is possible to edit the originals, but this can be difficult, because you must ensure that the resulting images have exactly the same height and width in pixels. You also need to maintain the difference in view point. It is easier to crop the 3D image.

For Side-by-Side or Crossover ones it is best to crop the original 2D images, as you can only crop the top and bottom of the 3D image.

Notes
Some badly matched images are too difficult for the aligning software.

For Anaglyph 3D, avoid images with all red or all cyan objects. They will look odd as they will only appear in one eye.

A nearby object in front of the main subject can cause strange effects when the camera's depth of field is high.'''))

# Selecting photos to use -------------------------------------------------------
helpPage.append(_('''File
To select a single set of 2D images which will all be used for the same 3D image, first use Open>File to select any file from the set. For example:

scenery1.jpg
scenery2.jpg
scenery3.jpg

Selecting any of these files will prepare you to process all of them. The program will create a 3D image for each pair of originals, so you are able to choose the best. It is not recommended to use more than 3 originals as the number of output images goes up dramatically:

2 originals produce  1 3D image
3 originals produce  3 3D images
4 originals produce  6 3D images
5 originals produce 10 3D images

All the 3D images in the set will get the same original filename as the originals, with the final characters from both, followed by a letter for the 3D format and a letter for the style. For example:

scenery12AN.jpg was made from scenery1.jpg for the left image and scenery2.jpg for the right.
scenery13AN.jpg was made from scenery1.jpg for the left image and scenery3.jpg for the right.

They are in Anaglyph format with Normal style.

Anaglyph = A
Side-by-Side = S
Crossover = C

Normal = N
Popout = P

Left and right images ending in L and R would produce a 3D image called sceneryLRAN.jpg.

Folder
To select all the image sets in a folder, use Open>Folder.

External Disks
If your photos are on an external disk, you need to give Popout3D permission to use it. Assuming you have mounted that disk at /mnt/Data/Pictures:
Use Gnome Software to Install Flatseal.
Run Flatseal > Popout3D > Filesystem > Other files > Click the folder symbol > Add /mnt/Data/Pictures'''))

# 3D Image options -------------------------------------------------------------
helpPage.append(_('''Choose one of the three formats:

Anaglyph
A red/cyan coloured 3D image viewed with coloured spectacles. These are available very cheaply on the Web.

Side-by-Side
A Side-by-Side 3D image with the left-hand image on the left, the right-hand on the right. To see these you need a 3D headset which you put your smartphone into, although with practice some people can see these without.

Crossover
A Side-by-Side 3D image but viewed with eyes crossed. The right-hand image is on the left, the left-hand on the right.

Choose one of the two styles. If you don't get a good result, it is worth trying the other style to see if it works better for this pair of images:

Normal
Use for most subjects. The processing now aligns even poorly matched 2D images to create 3D images without unwanted artefacts.

Popout
Use for subjects which are close to the camera, where the aim is to create a dramatic effect. To achieve this, the camera should be moved rather more than usual between photos, but still pointing at the same part of the subject.

Aligned 2D Images
The creation process corrects misalignments between the left and right images, and creates new 2D images which are then merged into a 3D image. The new 2D images are deleted afterwards. If you want to try a different method of displaying 3D images, you can save them by selecting "Aligned 2D Images">Save. They will have names like PhotoL-RN.tif, the RN shows that this lefthand image matches a right one called PhotoR-LN.tif with the Normal style.

Notes
The alignment process has been improved. In previous versions, with 2D images which were particularly poorly matched, the 3D image sometimes had coloured fringes on the left or right hand side of objects. The Popout style rarely differed from Normal and even then only a little.'''))

# Create -----------------------------------------------------------------------
helpPage.append(_('''For the 3D effect to work it is essential that each pair of images is perfectly aligned vertically and in rotation. This is very difficult to achieve when holding a camera and even by editing the 2D images. This app does it for you, it may take about 20 seconds per 3D image.

An existing 3D image will not be overwritten. Therefore if you wish to re-Create a 3D image, you will first need to move, rename or delete the existing one.

The heading of the info panel at the bottom left of the screen shows that the app starts in "File/Folder Selection" mode.

[Queue]
Click on the [Queue] button to enter Queue mode (see info panel heading). The labels on the two buttons in the Create panel will change to [Reset] and [Create].
The information panel will show a queue of the 3D images which Popout3D will try to create. If the name is in red, the pair of images is unsuitable:
- If the name is followed by (Dimensions) the left and right images have different heights and/or widths in pixels.
- If the name is followed by (File types) the left and right images are of different image file types.
- If the name is followed by (EXIF tags Left photo) or (EXIF tags Right photo), the EXIF tag which gives the orientation of the photo is missing or invalid.
The next step will ignore them.
If the list in the information panel does not have the 3D images you want, click [Reset] to go back to "File/Folder Selection" mode and start again.

[Create]
You are now in Create mode (see info panel heading).
If you are happy with the queue of images to be created, click Create. After a while, the first 3D image will appear automatically. If there are more, you can use the [<] and [>] buttons to find them.  Only images you have just created will be shown.
If it was not possible to correctly align the original 2D images, the name will appear in red followed by (Alignment). The creation process will ignore them.
If the creation process is taking too long, you can stop it by clicking the [Stop] button.

[Show All]
When you have finished checking the new images, click [Show All] to go back to "File/Folder Selection" mode, which will now include both old and new images.

Notes
Some 2D image pairs are too badly matched to be aligned by the software.

Some options are disabled in Queue and Create modes.

Settings from previous versions of the program are not loaded.

Always keep the original 2D photos. You may spot a problem with the 3D image, or the software may be updated and you want to try again.

If you can't remember which original photo was the left-hand one and which was the right-hand one:
  Anaglyph: Create an anaglyph 3D image. If it doesn't look right, try the glasses on upside down, so the lenses swap sides. If the 3D effect now works, swap the left and right images, then create a new 3D image.
  Side-by-Side or Crossover: Create one of each format and compare them. If the image in the format you don't want works better, swap the left and right images, then create a new 3D image in the format you want.

The 3D images will lose most EXIF tags - technical details about the image - as the two original photos will have had different values.

Portrait images from a mobile phone may actually be landscape photos with an EXIF orientation tag. Some older phones produced photos with non-standard tags. This could cause problems with creating 3D images from portrait photos on those phones.
'''))

# View -------------------------------------------------------------------------
helpPage.append(_('''Scroll backwards and forwards through the images using < and >.
Click [F11] for Fullscreen mode and [F11] or [ESC] to return.

All
All the images which follow the naming rules will be shown.

2D
Only 2D images which follow the naming rules will be shown.

3D
Only 3D images which follow the naming rules will be shown.

Triptych
3D images will be shown at the top with the 2D images they were created from shown beneath.

3D Image Types
See the Create page for explanations. If you have created more than one type of 3D image, these buttons allow you to show only one type at a time.

Aligned 2D Images
Popout3D doesn't show these, you would need to use a photo viewer to see them.

[Delete]
If the information panel shows that you are in "File/Folder Selection" mode or "New 3D Images" mode you may delete a 3D image when it is displayed.
To ensure that you don't lose original photos, 2D images cannot be deleted from within Popout3D. You can delete them using your file manager.

Notes
You may need to view 3D images from further away than you might expect.'''))

#-------------------------------------------------------------------------------
# tooltips
tipDelete     = _('Delete a 3D image')
tipQueue      = _('Make a queue of 3D images from the files selected by Folder or File')
tipProcess    = _('Create the 3D images shown in the queue')
tipReset      = _('Clear the queue and show the list selected by Folder or File')

tipStop       = _('Stop the creation process and show the list of images created so far')
tipShowall    = _('Clear the list of new 3D images and show the list selected by Folder or File')

tipNext       = _('Show next image')
tipPrev       = _('Show previous image')
tipOpen       = _('Select a folder or file')
tipStripey    = _('Menu')

tip2D         = _('Show only 2D images')
tipTriptych   = _('Show 3D images above the 2D images they came from')
tip3D         = _('Show only 3D images')
tipAll        = _('Show all images')
tipAnaglyph   = _('A 3D image with the left-hand image red and the right-hand image cyan')
tipSidebyside = _('A 3D image with the left-hand image on the left and the right-hand image on the right')
tipCrossover  = _('A 3D image with the left-hand image on the right and the right-hand image on the left')
tipNormal     = _('A normal 3D image')
tipPopout     = _('A 3D image which may appear to stand out in front of the screen')
tipRetain     = _('Save the aligned 2D images')

#===============================================================================
# Module-level functions: use only arguments or true globals

def on_close_request(*args):
  stop_event.set()
  shutil.rmtree(workfold, ignore_errors=True)
  return False  # allows GTK to actually close the window

def on_menu_quit(action, param): #60# Window closed with Quit
  shutil.rmtree(workfold, ignore_errors=True)
  win.close()

# Runs in a worker thread. Kept outside on_activate on purpose:
# it must not touch GTK widgets directly (use GLib.idle_add for that).
def processPairlist(stop_event, callback, pairlist, myfold, workfold, findNextImage, labelInfo):
  #local tagL, tagR, foldL, foldR foldL and foldR are for when a portrait needs rotating, log, first, fields, PLrecord, VLrecord

  first = True
  try:
    infotext = ''
    for PLrecord in pairlist:
      if stop_event.is_set():
        break
      else:
        newfile = PLrecord[0][0]; leftn = PLrecord[0][1]; rightn = PLrecord[0][2]; newformatcode = PLrecord[0][3]; newstylecode = PLrecord[0][4]; newext = PLrecord[0][5]; tagL = PLrecord[0][6]; tagR = PLrecord[0][7]

        fileout  = newfile+leftn+rightn+newformatcode+newstylecode+'.'+newext
        fileleft  = newfile+leftn+'.'+newext
        fileright = newfile+rightn+'.'+newext

        # Portrait photos - turn image if needed and put into workfold
        foldL = foldR = myfold

        if tagL in ['3', '6', '8']: # rotate image
          if os.path.isfile(myfold+fileleft):
            try:
              image = Image.open(myfold+fileleft)
              exif = image.getexif()
              image = ImageOps.exif_transpose(image)
              exif[274] = 1

              #image.save(workfold+fileleft, quality=95, subsampling='4:4:4')
              if newext in tifext:
                image.save(workfold+fileleft, exif=exif)
              else:
                image.save(workfold+fileleft, quality=95, subsampling='4:4:4', exif=exif)
              foldL = workfold
            except:
              viewlist.append([str(PLrecord[0][0]) + str(PLrecord[0][1]) + str(PLrecord[0][2]) + str(PLrecord[0][3]) + str(PLrecord[0][4]), PLrecord[0][5], '3D', _('EXIF tags Left image')])
              continue
            finally:
              if image is not None:
                image.close()

        if tagR in ['3', '6', '8']: # rotate image
          if os.path.isfile(myfold+fileright):
            try:
              image = Image.open(myfold+fileright)
              exif = image.getexif()
              image = ImageOps.exif_transpose(image)
              exif[274] = 1

              #image.save(workfold+fileright, quality=95, subsampling='4:4:4')
              if newext in tifext:
                image.save(workfold+fileright, exif=exif)
              else:
                image.save(workfold+fileright, quality=95, subsampling='4:4:4', exif=exif)
              foldR = workfold
            except:
              viewlist.append([str(PLrecord[0][0]) + str(PLrecord[0][1]) + str(PLrecord[0][2]) + str(PLrecord[0][3]) + str(PLrecord[0][4]), PLrecord[0][5], '3D', _('EXIF tags Right image')])
              continue
            finally:
              if image is not None:
                image.close()

        #~~~
        #args = ['align_image_stack', '-S', '-C', '-i', '--align-to-first', '-d', '-x', '-y', '-z', '-c', '15', '-g', '7', '--corr=0.7']

        if newstylecode == 'P': # Popout
          #args = ['align_image_stack', '-S', '-C', '-i', '--use-given-order', '-x', '-y', '-z', '-c', '15', '-g', '7', '--corr=0.7']
          args = ['align_image_stack', '-S', '-C', '-i', '--use-given-order', '-x', '-y', '-z']
        else:
          args = ['align_image_stack', '-C', '-i', '--use-given-order', '-y'] # Normal
  
        #filenames
        args += ['-a', workfold + fileout, foldR + fileright, foldL + fileleft] 

        print('Aligning'+' ', workfold+fileout)
        result = subprocess.run(args, stdout=subprocess.DEVNULL)

        if result.returncode == 0: # AIS has succeeded

          # load left and right images
          image_left  = Image.open(workfold+fileout+'0001.tif')
          image_right = Image.open(workfold+fileout+'0000.tif')

          # merge the files, put result in myfold
          if formatcode == 'A': # Anaglyph
            Lred   = image_left.getchannel('R')
            Rgreen = image_right.getchannel('G')
            Rblue   = image_right.getchannel('B')

            #easter egg for anaglyph colour
            if test:
              balance = 115
              print ('balance: ', balance)
              Lred = Lred.point(lambda i: i * 100 // balance)
              Rgreen = Rgreen.point(lambda i: i * balance // 100)
              Rblue = Rblue.point(lambda i: i * balance // 100)

            # merge the 3 colours
            image_new = Image.merge('RGB', (Lred, Rgreen, Rblue))

          elif formatcode == 'S': # Side-by-Side
            image_width = int(image_left.size[0]) ; image_height = int(image_left.size[1])
            # Process double-width blank new image
            image_new = Image.new('RGB', (image_width * 2, image_height), color=0)
            # paste left image into new image on the left
            image_new.paste(image_left, (0, 0, image_width, image_height))
            # paste right image into new image on the right
            image_new.paste(image_right, (image_width, 0, 2 * image_width, image_height))

          else : # Crossover
            image_width = int(image_left.size[0]) ; image_height = int(image_left.size[1])
            # Process double-width blank new image
            image_new = Image.new('RGB', (image_width * 2, image_height), color=0)
            # paste right image into new image on the left
            image_new.paste(image_right, (0, 0, image_width, image_height))
            # paste left image into new image on the right
            image_new.paste(image_left, (image_width, 0, 2 * image_width, image_height))

          # subsampling doesn't work for TIF files
          if newext in tifext:
            image_new.save(myfold+fileout)
          else:
            image_new.save(myfold+fileout, quality=95, subsampling='4:4:4')

          # close delete input and delete intermediate files
          image_left.close() ; image_right.close()

          print('Aligning has worked for ', workfold+fileout)
          viewlist.append([str(PLrecord[0][0]) + str(PLrecord[0][1]) + str(PLrecord[0][2]) + str(PLrecord[0][3]) + str(PLrecord[0][4]), PLrecord[0][5], '3D', ''])

        else:
          print('Aligning has failed for ', workfold+fileout)
          viewlist.append([str(PLrecord[0][0]) + str(PLrecord[0][1]) + str(PLrecord[0][2]) + str(PLrecord[0][3]) + str(PLrecord[0][4]), PLrecord[0][5], '3D', _('Alignment')])

        if first:
          first = False
          viewind = 0
          GLib.idle_add(findNextImage, '<') # as that's in the GTK thread

        infotext = ''
        for VLrecord in viewlist:
          if VLrecord[3] == '':
            infotext += VLrecord[0] + '\n'
          else:
            infotext += '<span foreground="red">' + VLrecord[0] + ' (' + VLrecord[3] + ')</span>\n'
        GLib.idle_add(labelInfo.set_markup, infotext) # as that's in the GTK thread

        # remove turned images if they exist
        if os.path.isfile(workfold+fileleft):
          os.remove(workfold+fileleft)
        if os.path.isfile(workfold+fileright):
          os.remove(workfold+fileright)

        if os.path.isfile(workfold+fileout+'0001.tif'):
          if retain:
            #shutil.copy(workfold+fileout+'0001.tif', myfold+newfile+leftn+'('+leftn+rightn+newstylecode+').tif') # up to 49
            shutil.copy(workfold+fileout+'0001.tif', myfold+newfile+leftn+retainchar+rightn+newstylecode+'.tif')
          os.remove(workfold+fileout+'0001.tif')
        if os.path.isfile(workfold+fileout+'0000.tif'):
          if retain:
            #shutil.copy(workfold+fileout+'0000.tif', myfold+newfile+rightn+'('+leftn+rightn+newstylecode+').tif') # up to 49
            shutil.copy(workfold+fileout+'0000.tif', myfold+newfile+rightn+retainchar+leftn+newstylecode+'.tif')
          os.remove(workfold+fileout+'0000.tif')

  except Exception as e:
    print('Worker error:', e)
  finally:
    # runs on natural finish, Stop, or an exception
   GLib.idle_add(callback, None, 'Finished')

def on_activate(app):
  global viewind, GbuttonLeft, win, viewlist

  win = Gtk.ApplicationWindow(application=app)
  win.maximize()
  win.header = Gtk.HeaderBar()
  win.set_titlebar(win.header)
  win.connect('close-request', on_close_request)





  # BEGIN FULLSCREEN TOGGLE (F11)
  def toggle_fullscreen(*_):
    if win.is_fullscreen():
      win.unfullscreen()
    else:
      win.fullscreen()

  action = Gio.SimpleAction.new("fullscreen", None)
  action.connect("activate", toggle_fullscreen)
  win.add_action(action)
  app.set_accels_for_action("win.fullscreen", ["F11"])

  # --- Esc to leave fullscreen ---
  def on_key(ctrl, keyval, keycode, state):
    if keyval == Gdk.KEY_Escape and win.is_fullscreen():
      win.unfullscreen()
      return True
    return False

  key_ctrl = Gtk.EventControllerKey()
  key_ctrl.connect("key-pressed", on_key)
  win.add_controller(key_ctrl)

  # --- Hide the header bar and options while fullscreen ---
  def on_fullscreen_changed(*_):
    show = not win.is_fullscreen()
    win.header.set_visible(show)
    boxOptions.set_visible(show)        # the whole sidebar
    #separatorDisplay.set_visible(show)  # the vertical divider, if it's in boxDisplay

  win.connect("notify::fullscreened", on_fullscreen_changed)
  win.present()
  #win.connect('close-request', on_close_request)

  #-----------------------------------------------------------------------------
  def askInfo(widget, response):
    global viewind
    widget.destroy()

  def askSettings(widget, response):
    if response == Gtk.ResponseType.OK:
      with open(configfold + settingsfile, 'w') as fn:
        try:
          fn.write(version+'\n')
          fn.write(myfold+'\n')
          fn.write(myfile+'\n')
          fn.write(myext+'\n')
          fn.write(formatcode+'\n')
          fn.write(stylecode+'\n')
          fn.write(viewDim+'\n')
          fn.write(viewType+'\n')
          if retain:
            fn.write('True\n')
          else:
            fn.write('False\n')
          fn.write(str(ratio)+'\n')
        except:
          print('Failed to write preference file')
    widget.destroy()

  def doDelete(widget, response):
    global viewlist, viewind

    ok = True
    try:
      os.remove(myfold + viewlist[viewind][0]+'.'+viewlist[viewind][1])
    except:
      ok = False
      showInfo(_('File not found'))

    #remake list as deleted one has gone
    if ok:
      del viewlist[viewind]
      viewlist = sorted(viewlist)
      makelabelInfo(); findNextImage('<')

    widget.destroy()

  #-----------------------------------------------------------------------------
  def showInfo(messtext):
    message = Gtk.MessageDialog(title = _('Information'), text = messtext)
    message.add_buttons(_('OK'), Gtk.ResponseType.OK)
    message.set_transient_for(win); message.set_modal(win)
    message.set_default_response(Gtk.ResponseType.OK)
    message.connect('response', askInfo)#parameter
    message.set_visible(True)

  def showDelete():
    message = Gtk.MessageDialog(title = _('Are you sure?'),
      text = _('This will delete') +' ' + viewlist[viewind][0]+'.'+viewlist[viewind][1])
    message.add_buttons(_('Cancel'), Gtk.ResponseType.CANCEL, _('Delete'), Gtk.ResponseType.OK)
    message.set_transient_for(win); message.set_modal(win)
    message.set_default_response(Gtk.ResponseType.OK)
    #message.connect('response', ask, 'delete')
    message.connect('response', doDelete)
    message.set_visible(True)

  def showSettings(action, button):
    message = Gtk.MessageDialog(title = _('Are you sure?'), text = _('This will save your current settings as the defaults'))
    message.set_transient_for(win); message.set_modal(win)
    message.add_buttons(_('Cancel'), Gtk.ResponseType.CANCEL, _('Save'), Gtk.ResponseType.OK)
    message.set_default_response(Gtk.ResponseType.OK)
    message.connect('response', askSettings)
    message.set_visible(True)

  def showAbout(action, button):
    message = Gtk.AboutDialog(transient_for=win, modal=True)
    # Comes from the standard icon so no need for directory
    # logofile MUST NOT HAVE .png on the end! from RPM.
    # MUST NOT HAVE directory name or .png on the end! from Snap
    message.set_logo_icon_name(logofile)
    message.set_program_name('Popout3D')
    message.set_version(environment + ' ' + version)
    message.set_comments(_('Create a 3D image from ordinary photographs'))
    message.set_website_label('Popout3D ' + _('on') + ' GitHub')
    message.set_website('https://github.com/PopoutApps/popout3d')
    message.set_copyright(_('Copyright') + ' 2022 - 2026 Chris Rogers')
    message.set_license_type(Gtk.License.GPL_3_0)
    message.set_authors(['PopoutApps']) # Shows under 'processed by' probably translated by GTK.
    message.add_credit_section(section_name=_('Image Alignment'), people=['Hugin'])

    message.add_credit_section(section_name='Flatpak', people=['"chrisawi"', 'Alexander Mikhaylenko', 'Hubert Figuière', 'Bartłomiej Piotrowski','Nick Richards'])

    '''
    if environment == 'Snap': #44
      message.add_credit_section(section_name=_('Snap Package'), people=[''])
    elif environment == 'RPM': #44
      message.add_credit_section(section_name=_('RPM Package'), people=[''])
    '''
    message.set_visible(True)

  def showHelp(action, button):
    message = Gtk.Window()
    message.set_title(_('How to use Popout3D'))
    message.set_default_size(1000, 700)
    message.set_child(notebook)
    message.set_transient_for(win)
    message.set_modal(True)
    message.present()

  def showForum(action, button):
    result = webbrowser.open(urlForum)

  def readSettings():
    global version, myfold, myfile, myext, formatcode, stylecode, viewDim, scope, viewType, firstrun, retain, ratio
    # local okpref, okcol, ver, i
    # Preference file is not present when program is installed, so shows whether this is the first run.

    # Process settings array
    prefdata = []
    for i in range(10):
      prefdata.append('')

    # load settings file, if file not found or is wrong version skip to end
    # if any fields are bad, replace with default
    okpref = True
    try:
      with open(configfold + settingsfile, 'r') as infile:
        ver = infile.readline()[:-1]
        if ver != version:
          okpref = False
    except:
      okpref = False

    if okpref:
      try:
        with open(configfold + settingsfile, 'r') as infile:
          for i in range(0, 10):
            prefdata[i] = infile.readline()
            prefdata[i] = prefdata[i][:-1]
      except:
        okpref = False

    if okpref:
      if os.path.exists(prefdata[1]):
        myfold = prefdata[1]
      else:
        myfold = homefold #1.5.31

      myfile = prefdata[2] ; myext = prefdata[3]; scope = 'File'
      #153 note this doesn't check the ? character is valid, but it shouldn't be possible
      # to save an invalid one. Should only occur if preference file was edited
      if not glob.glob(myfold+'/'+myfile+'?.'+myext):
        myfile == ''; myext == ''; scope = 'Folder' #1.5.31

      if prefdata[4] in ['A', 'S', 'C']: # Anaglyph/Side-by-Side/Crossover
        formatcode = prefdata[4]
      else:
        formatcode = 'A'

      if prefdata[5] in ['N','P']: # Normal (Level)/Popout
        stylecode = prefdata[5]
      else:
        stylecode = 'N'

      if prefdata[6] in ['All', '2D', '3D', 'Triptych']:
        viewDim = prefdata[6]
      else:
        viewDim = 'All'

      if (prefdata[7][0] in 'A-' and prefdata[7][1] in 'S-' and prefdata[7][2] in 'C-'
        and  prefdata[7][3] in 'N-' and prefdata[7][4] in 'P-'):
        viewType = prefdata[7]
      else:
        viewType = 'ASCNP'

      if prefdata[8] in ['True', 'False']:
        if prefdata[8] == 'True':
          retain = True
        else:
          retain = False
      else:
        retain = False

      try:
        ratio = real(prefdata[9])
        if not (ratio >= 75 and ratio <= 125):
          ratio = 100
      except:
        ratio = 100

    if okpref:
      firstrun = False
    else: # defaults
      #version already set
      myfold = homefold #1.5.31
      myfile = '' #1.5.31
      myext = '' #1.5.31
      formatcode = 'A'
      stylecode = 'N'
      viewDim = 'All'
      viewType = 'ASCNP'
      retain = False
      ratio = 100

      # write pref file anyway in case mydir/myfile have been deleted or any other problem
      with open(configfold + settingsfile, 'w') as fn:
        fn.write(version+'\n')
        fn.write(myfold+'\n')
        fn.write(myfile+'\n')
        fn.write(myext+'\n')
        fn.write(formatcode+'\n')
        fn.write(stylecode+'\n')
        fn.write(viewDim+'\n')
        fn.write(viewType+'\n')
        if retain:
          fn.write('True\n')
        else:
          fn.write('False\n')
        fn.write(str(ratio)+'\n')
  #-----------------------------------------------------------------------------
  #Returns orientation, except 'notfound' if file missing and 'tagerror' if exif flags not available.
  def exif(newfilename, newext):
    global pixbuf
    # local orientationTag

    orientationTag = ''
    if os.path.isfile(myfold+newfilename+'.'+newext):
      try:
        image = Image.open(myfold+newfilename+'.'+newext)
      except:
        return 'notfound'
    else:
      return 'notfound'

    try:
        image_exif = image.getexif()
        orientation = image_exif.get(274)

        if orientation not in range(1, 9):
            return 'tagerror'

        return str(orientation)

    except Exception as err:
        print('EXIF error:', err)
        return 'tagerror'

    finally:
        image.close()

  #-----------------------------------------------------------------------------
  # Finding the right image
  #-----------------------------------------------------------------------------
  # When View selections are changed, find an image which matches
  def findViewImage():
    global viewind
    # local searchlength, charL, charR, viewindL, viewindR, viewindN

    if len(viewlist) > 0:
      searchfilename = viewlist[viewind][0]; searchlength = -1
      searchext = viewlist[viewind][1]; imageDim = viewlist[viewind][2]
      charL = charR = ''; viewindL = viewindR = viewindN = -1

      if not (viewDim == 'All' or viewDim == imageDim or (viewDim == 'Triptych' and imageDim == '3D')):
        # switching viewDim to 2D
        # get basic filename, length and 2 characters
        if viewDim == '2D' and imageDim == '3D':
          searchname = searchfilename[:-4];  searchlength = len(searchname)
          charL = searchfilename[-4]; charR = searchfilename[-3]

          # search through list
          viewindL = viewindR = viewindN = -1
          for record in viewlist:
            if record[1] == searchext and record[2] == '2D':
              if viewindL < 0 and searchname+charL in record[0][:searchlength+1]:
                viewindL = viewlist.index(record) # L of 3D image matches a 2D image
              elif viewindR < 0 and searchname+charR in record[0][:searchlength+1]:
                viewindR = viewlist.index(record) # R of 3D image matches a 2D image
              elif viewindN < 0 and searchname in record[0][:searchlength]:
                viewindN = viewlist.index(record) # match for basic name

        # switching viewDim to 3D
        # get basic filename and 1 character
        elif viewDim in ('3D', 'Triptych') and imageDim == '2D':
          searchname = searchfilename[:-1];  searchlength = len(searchname)
          charL = searchfilename[-1]; charR = ''

          # search through list
          viewindL = viewindR = viewindN = -1
          for record in viewlist:
            if (record[1] == searchext and record[2] == '3D'
              and record[0][-2] in viewType and record[0][-1] in viewType):
              if viewindL < 0 and searchname+charL in record[0][:searchlength+1]:
                viewindL = viewlist.index(record) # char of 2D image matches 1st char of a 3D image
              elif viewindR < 0 and searchname+charL in record[0][:searchlength]+record[0][-3]:
                viewindR = viewlist.index(record) # char of 2D image matches 2nd char of a 3D image
              elif viewindN < 0 and searchname in record[0][:searchlength]:
                viewindN = viewlist.index(record) # match for basic name

        if viewindL > -1:
          viewind = viewindL
        elif viewindR > -1:
          viewind = viewindR
        elif viewindN > -1:
          viewind = viewindN
        else:
          viewind = 0

    showImage()

  #-----------------------------------------------------------------------------
  # When Create selections are changed, find an image which matches
  def findCreateImage():
    global viewind
    # local searchlength, charL, charR, viewindL, viewindR, viewindN

    if len(viewlist) > 0:
      # Details of current image
      searchfilename = viewlist[viewind][0]; searchext = viewlist[viewind][1]
      searchname = searchfilename[:-4];  searchlength = len(searchname)
      charL = searchfilename[-4]; charR = searchfilename[-3]
      charF = searchfilename[-2]; charS = searchfilename[-1]

      # might be still valid, if not search viewlist
      if not (charF in viewType and charS in viewType):
        viewindLR = viewindL = viewindR = viewindName = -1
        for record in viewlist:
          if (record[1] == searchext and record[2] == '3D'
            and record[0][-2] in viewType and record[0][-1] in viewType
             ):
            if viewindLR < 0 and searchname+charL+charR in record[0][:searchlength+2]:
              viewindLR = viewlist.index(record) # both L and R chars match
            # rest same as 2D to 3D
            elif viewindL < 0 and searchname+charL in record[0][:searchlength+1]:
              viewindL = viewlist.index(record) # charL matches
            #elif viewindR < 0 and searchname+charL in record[0][:searchlength]+record[0][-3]:
            elif viewindR < 0 and searchname+charR in record[0][:searchlength]+record[0][-3]:
              viewindR = viewlist.index(record) # charR matches
            elif viewindName < 0 and searchname in record[0][:searchlength]:
              viewindName = viewlist.index(record) # only basic name matches

        if viewindLR > -1:
          viewind = viewindLR
        elif viewindL > -1:
          viewind = viewindL
        elif viewindR > -1:
          viewind = viewindR
        elif viewindName > -1:
          viewind = viewindName
        else:
          viewind = 0

    showImage()

  #-----------------------------------------------------------------------------
  def findNextImage(direction):
    global viewind
    # local found

    newviewind = viewind
    if direction == '>':
      newviewind = newviewind +1
    else:
      newviewind = newviewind -1

    found = False
    while found == False and len(viewlist) > 0 and newviewind > -1 and newviewind < len(viewlist):

      if ((viewDim in ('All', '3D', 'Triptych') and viewlist[newviewind][2] == '3D'
        and viewlist[newviewind][0][-2] in viewType and viewlist[newviewind][0][-1] in viewType)
       or (viewDim in ('All', '2D') and viewlist[newviewind][2] == '2D')
          ):
        found = True
        viewind = newviewind; showImage()
        return
      elif direction == '<':
        newviewind = newviewind -1
      elif direction == '>':
        newviewind = newviewind +1
      else:
        break
    showImage()
    # if a further image wasn't found, leave viewind as it is.

  #-----------------------------------------------------------------------------
  def makepairlist(newfile, newformatcode, newstylecode, newext):
    global pairlist, viewDim #infotext
    # local imagestodo, imagesok
    #7# error field added to pairlist and changed to tuple

    # find out how many images there are in this set
    imagestodo = 0 ; imagesok = False

    # check for one with a digit at end
    for i in range (0, 10):
      if os.path.isfile(myfold+newfile+str(i)+'.'+newext):
        imagestodo = imagestodo + 1

    if imagestodo > 1:
      imagesok = True

    # check for pair with L at end and R at end

    if os.path.isfile(myfold+newfile+'L'+'.'+newext) and os.path.isfile(myfold+newfile+'R'+'.'+newext):
      imagesok = True

    if imagesok:
      # loop through all valid image pairs

      # digits at the end
      leftn = 0 ; rightn = 1
      while leftn < 9: # only single digits
        # look for images ending in 1-9
        rightn = leftn + 1
        while rightn < 10: # top number is 9
          # if left and right images exist and there is no existing 3D one
          if (
              os.path.isfile(myfold + newfile + str(leftn) + '.' + newext) and os.path.isfile(myfold + newfile + str(rightn) + '.' + newext)  # both 2D images exist
              and not os.path.isfile(myfold + newfile + str(leftn) + str(rightn) + newformatcode + newstylecode + '.' + newext)               # 3D image does not exist
              and not any((newfile, str(leftn), str(rightn), newformatcode, newstylecode, newext) == record[0] for record in pairlist)        # not already in pairlist
              ):
            tagL = exif(newfile+str(leftn), newext)
            tagR = exif(newfile+str(rightn), newext)
            pairlist.append([(newfile, str(leftn), str(rightn), newformatcode, newstylecode, newext, tagL, tagR),''])
          rightn = rightn + 1
        leftn = leftn + 1

      # look for images ending in L and R
      if (
          os.path.isfile(myfold+newfile+'L'+'.'+newext) and os.path.isfile(myfold+newfile+'R'+'.'+newext)             # both 2D images exist
          and not os.path.isfile(myfold+newfile+'LR'+newformatcode+newstylecode+'.'+newext)                           # 3D image does not exist
          and not any ((newfile, 'L', 'R', newformatcode, newstylecode, newext) == record[0] for record in pairlist)  # not already in pairlist
          ):
        tagL = exif(newfile+str(leftn), newext)
        tagR = exif(newfile+str(rightn), newext)
        pairlist.append([(newfile, 'L', 'R', newformatcode, newstylecode, newext, tagL, tagR),''])

  #-----------------------------------------------------------------------------
  # make viewlist for queue
  def makeViewlistQueue():
    global viewlist, viewind, pairlist
    # local record, infotext

    viewlist = []; infotext = ''

    for record in pairlist:
      viewlist.append([str(record[0][0]) + str(record[0][1]) + str(record[0][2]) + str(record[0][3]) + str(record[0][4]), record[0][5], '3D', ''])
      text = record[0][0] + record[0][1] + str(record[0][2]) + str(record[0][3]) + str(record[0][4]) + '.' + record[0][5]
      if record[1] == '':
        infotext += text + '\n'
      else:
        infotext += '<span foreground="red">' + text + ' (' + record[1] + ')</span>\n'

    viewind = 0

    if infotext != '':
      labelInfo.set_markup(infotext)
    else:
      labelInfo.set_markup(_('(None)'))

  # make viewlist for selected options
  def makeViewlistSelection():
    global viewlist, viewind, pairlist
    #local newfile, newext, infotext, tag, record
    tag = 'TAG'
    viewlist = []

    # 2D
    for newfile in os.listdir(myfold):
      newfile, newext = os.path.splitext(newfile) ; newext = newext[1:]
      if len(newfile) > 1:
        if newext in okext and newfile[-1] in okchar:
          # set: only add files in set to viewlist

          # file
          if scope == 'File':
            if len(newfile) == len(myfile) +1:
              if newfile[0:-1] == myfile and newext == myext:
                tag = exif(newfile, newext)
                viewlist.append([newfile, newext, '2D', tag])

          # folder
          elif scope == 'Folder':
            tag = exif(newfile, newext)
            viewlist.append([newfile, newext, '2D', tag])

    # 3D
    for newfile in os.listdir(myfold):
      newfile, newext = os.path.splitext(newfile) ; newext = newext[1:]
      if len(newfile) > 4:
        if (newext in okext
        and newfile[-4] in okchar and newfile[-3] in okchar
        and newfile[-2] in okformat and newfile[-1] in okstyle
        and newfile[-2] in viewType and newfile[-1] in viewType):

          # file
          if scope == 'File':
            if len(newfile) == len(myfile) +4:
              if newfile[0:-4] == myfile and newext == myext:
                tag = exif(newfile, newext)
                viewlist.append([newfile, newext, '3D', tag])

          # folder
          elif scope == 'Folder':
            tag = exif(newfile, newext)
            viewlist.append([newfile, newext, '3D', tag])

    viewlist = sorted(viewlist)
    viewind = 0

    makelabelInfo()

  #-----------------------------------------------------------------------------
  def showImage():
    global image1, imageL, imageR, boxOuter1, boxOuterL, boxOuterR, deleteOK
    #local newfilename1, newfilenameL, newfilenameR, newext1, newextL, newextR

    labelImage1.set_text('')
    labelImageL.set_text('')
    labelImageR.set_text('')

    for i in boxImage1:
      boxImage1.remove(i)
    for i in boxImageL:
      boxImageL.remove(i)
    for i in boxImageR:
      boxImageR.remove(i)

    if len(viewlist) > 0 and viewind > -1 and (
        (viewDim in ('All', '3D', 'Triptych') and viewlist[viewind][2] == '3D'
        and viewlist[viewind][0][-2] in viewType and viewlist[viewind][0][-1] in viewType
        )
      or
        (viewDim in ('All', '2D') and viewlist[viewind][2] == '2D')
      ):

      #viewingOptions delete button for 2D image
      if viewlist[viewind][2] == '2D' or not deleteOK:
        GbuttonDelete.set_sensitive(False)
      else:
        GbuttonDelete.set_sensitive(True)

      # two 2D images for triptych
      if viewDim == 'Triptych':

        # Left 2D image
        newfilenameL = viewlist[viewind][0][:-4]+viewlist[viewind][0][-4]; newextL = viewlist[viewind][1]
        labelImageL.set_markup('<b>'+newfilenameL+'.'+newextL+'</b>')

        if os.path.isfile(myfold+newfilenameL+'.'+newextL):
          orientationL = viewlist[viewind][3]
          if orientationL == '3': # upside down, so rotate 180 clockwise
            pixbuf = GdkPixbuf.Pixbuf.rotate_simple(GdkPixbuf.Pixbuf.new_from_file(myfold+newfilenameL+'.'+newextL), 180)
          elif orientationL == '6': # top at right so rotate 270 clockwise
            pixbuf = GdkPixbuf.Pixbuf.rotate_simple(GdkPixbuf.Pixbuf.new_from_file(myfold+newfilenameL+'.'+newextL), 270)
          elif orientationL == '8': #top pointing left so rotate 90 clockwise
            pixbuf = GdkPixbuf.Pixbuf.rotate_simple(GdkPixbuf.Pixbuf.new_from_file(myfold+newfilenameL+'.'+newextL), 90)
          elif orientationL == 'notfound':
            pixbuf = GdkPixbuf.Pixbuf.new_from_file(programfold+blankfile)
          else:
            pixbuf = GdkPixbuf.Pixbuf.new_from_file(myfold+newfilenameL+'.'+newextL)
        else:
          pixbuf = GdkPixbuf.Pixbuf.new_from_file(programfold+blankfile)

        imageL = Gtk.Picture.new_for_pixbuf(pixbuf)
        imageL.props.hexpand = True
        imageL.props.content_fit = Gtk.ContentFit.CONTAIN
        boxImageL.append(imageL)

        # Right 2D image
        newfilenameR = viewlist[viewind][0][:-4]+viewlist[viewind][0][-3]; newextR = viewlist[viewind][1]
        labelImageR.set_markup('<b>'+newfilenameR+'.'+newextR+'</b>')

        if os.path.isfile(myfold+newfilenameR+'.'+newextR):
          orientationR = viewlist[viewind][3]
          if orientationR == '3': # upside down, so rotate 180 clockwise
            pixbuf = GdkPixbuf.Pixbuf.rotate_simple(GdkPixbuf.Pixbuf.new_from__file_at_scale(myfold+newfilenameR+'.'+newextR), 180)
          elif orientationR == '6': # top at right so rotate 270 clockwise
            pixbuf = GdkPixbuf.Pixbuf.rotate_simple(GdkPixbuf.Pixbuf.new_from_file(myfold+newfilenameR+'.'+newextR), 270)
          elif orientationR == '8': #top pointing left so rotate 90 clockwise
            pixbuf = GdkPixbuf.Pixbuf.rotate_simple(GdkPixbuf.Pixbuf.new_from_file(myfold+newfilenameR+'.'+newextR), 90)
          elif orientationR == 'notfound':
            pixbuf = GdkPixbuf.Pixbuf.new_from_file(programfold+blankfile)
          else:
            pixbuf = GdkPixbuf.Pixbuf.new_from_file(myfold+newfilenameR+'.'+newextR)
        else:
          pixbuf = GdkPixbuf.Pixbuf.new_from_file(programfold+blankfile)

        imageR = Gtk.Picture.new_for_pixbuf(pixbuf)
        imageR.props.hexpand = True
        imageR.props.content_fit = Gtk.ContentFit.CONTAIN
        boxImageR.append(imageR)

      # image 1 must be last so it doesn't take all the space in a Triptych
      newfilename1 = viewlist[viewind][0]; newext1 = viewlist[viewind][1]
      labelImage1.set_markup('<b>'+newfilename1+'.'+newext1+'</b>')

      if os.path.isfile(myfold+newfilename1+'.'+newext1):
        orientation1 = viewlist[viewind][3]
        if orientation1 == '3': # upside down, so rotate 180 clockwise
          pixbuf = GdkPixbuf.Pixbuf.rotate_simple(GdkPixbuf.Pixbuf.new_from_file(myfold+newfilename1+'.'+newext1), 180)
        elif orientation1 == '6': # top at right so rotate 270 clockwise
          pixbuf = GdkPixbuf.Pixbuf.rotate_simple(GdkPixbuf.Pixbuf.new_from_file(myfold+newfilename1+'.'+newext1), 270)
        elif orientation1 == '8': #top pointing left so rotate 90 clockwise
          pixbuf = GdkPixbuf.Pixbuf.rotate_simple(GdkPixbuf.Pixbuf.new_from_file(myfold+newfilename1+'.'+newext1), 90)
        elif orientation1 == 'notfound': # file missing #redundant
          pixbuf = GdkPixbuf.Pixbuf.new_from_file(programfold+blankfile)
        else: #already upright or could not be determined
          pixbuf = GdkPixbuf.Pixbuf.new_from_file(myfold+newfilename1+'.'+newext1)
      else: # not found
        pixbuf = GdkPixbuf.Pixbuf.new_from_file(programfold+blankfile)

    else:
      pixbuf = GdkPixbuf.Pixbuf.new_from_file(programfold+blankfile)

    image1 = Gtk.Picture.new_for_pixbuf(pixbuf)
    image1.props.hexpand = True; image1.props.vexpand = True
    image1.props.content_fit = Gtk.ContentFit.CONTAIN

    boxImage1.append(image1)

  #-----------------------------------------------------------------------------
  def checkPairlist(): #7# modified to mark bad images rather than remove them
    global pairlist, infotext
    #local record, existsLeft, existsRight, imageLeftFormat, imageRightFormat, imageLeftSize, imageRightSize, qlist
    # rewritten for extra field with error

    # pairlist record ['DONEtest', 'L', 'R', 'A', 'N', 'jpg', '8', '8']
    # viewlist record ['DONEtestL', 'png', '2D', '8']
    for record in pairlist: # open images and get image type and size
      try:
        #image = Image.open(myfold+record[0]+record[1]+'.'+record[5])
        image = Image.open(myfold+record[0][0]+record[0][1]+'.'+record[0][5])
        imageLeftFormat = image.format ; imageLeftSize = image.size
        existsLeft = True
        image.close()
      except:
        existsLeft = False; record[1] = _('No left image')
        #pairlist.remove(record);
      try:
        image = Image.open(myfold+record[0][0]+record[0][2]+'.'+record[0][5])
        imageRightFormat = image.format ; imageRightSize = image.size
        existsRight = True
        image.close()
      except:
        #pairlist.remove(record)
        existsRight = False; record[1] = record[1] + _('No right image')

      if existsLeft and existsRight:
        if imageLeftFormat != imageRightFormat:
          #pairlist.remove(record)
          record[1] = record[1] + _('File types')
        else:
          if imageLeftSize != imageRightSize:
            #pairlist.remove(record)
            record[1] = record[1] + _('Dimensions')

    infotext = ''
    for record in pairlist:
      text = record[0][0] + record[0][1] + '.' + record[0][5]
      if record[1] == '':
        infotext += text + '\n'
      else:
        infotext += '<span foreground="red">' + text + ' (' + record[1] + ')''</span>\n'

  #-----------------------------------------------------------------------------
  def buttonPrev(button):
    findNextImage('<')

  def buttonNext(button):
    findNextImage('>')

  #-----------------
  # if viewing 2D only is selected, stops selecting 3D viewing Options
  def viewOptions(x):
    GtickViewAnaglyph.set_sensitive(x)
    GtickViewSidebyside.set_sensitive(x)
    GtickViewCrossover.set_sensitive(x)
    GtickViewNormal.set_sensitive(x)
    GtickViewPopout.set_sensitive(x)

  def makelabelInfo(): # for when view viewDim changes #>
    #global labelInfo

    infotext = ''
    for record in viewlist:
      if   ((record[2] == '2D' and viewDim in ('All', '2D'))
        or  (record[2] == '3D' and viewDim in ('All', '3D', 'Triptych') and record[0][-2:-1] in viewType and record[0][-1:] in viewType)
         ):
        infotext = infotext+record[0]+'.'+record[1]+'\n'

    if infotext != '':
      labelInfo.set_text(infotext)
    else:
      labelInfo.set_text(_('(None)'))

  # if not startup: because these are set during startup before viewlist exists
  def tickViewAll(menuitem):
    global viewDim
    if menuitem.get_active():
      viewDim = 'All'
      viewOptions(True)
      if not startup:
        findViewImage()
      makelabelInfo() #>

  def tickView2D(menuitem):
    global viewDim
    if menuitem.get_active():
      viewDim = '2D'
      viewOptions(False)
      if not startup:
        findViewImage()
      makelabelInfo()

  def tickView3D(menuitem):
    global viewDim
    if menuitem.get_active():
      viewDim = '3D'
      viewOptions(True)
      if not startup:
        findViewImage()
      makelabelInfo()

  def tickViewTriptych(menuitem):
    global viewDim
    if menuitem.get_active():
      viewDim = 'Triptych'
      viewOptions(True)
      if not startup:
        findViewImage()
      makelabelInfo()

  # view format
  def tickViewAnaglyph(menuitem):
    global viewType, undoing

    # in case set by program
    if undoing:
      return

    # If this was the last ticked button, put the tick back and stop
    if not GtickViewAnaglyph.get_active() and not GtickViewSidebyside.get_active() and not GtickViewCrossover.get_active():
      undoing = True
      GtickViewAnaglyph.set_active(True)
      undoing = False
      return

    if menuitem.get_active():
      viewType = viewType[:0] + 'A' + viewType[1:]
    else:
      viewType = viewType[:0] + '-' + viewType[1:]
    if not startup:
      findCreateImage()
    makelabelInfo()

  def tickViewSidebyside(menuitem):
    global viewType, undoing

    if undoing:
      return

    if not GtickViewAnaglyph.get_active() and not GtickViewSidebyside.get_active() and not GtickViewCrossover.get_active():
      undoing = True
      GtickViewSidebyside.set_active(True)
      undoing = False
      return

    if menuitem.get_active():
      viewType = viewType[:1] + 'S' + viewType[2:]
    else:
      viewType = viewType[:1] + '-' + viewType[2:]
    if not startup:
      findCreateImage()
    makelabelInfo()

  def tickViewCrossover(menuitem):
    global viewType, undoing

    if undoing:
      return

    if not GtickViewAnaglyph.get_active() and not GtickViewSidebyside.get_active() and not GtickViewCrossover.get_active():
      undoing = True
      GtickViewCrossover.set_active(True)
      undoing = False
      return

    if menuitem.get_active():
      viewType = viewType[:2] + 'C' + viewType[3:]
    else:
      viewType = viewType[:2] + '-' + viewType[3:]
    if not startup:
      findCreateImage()
    makelabelInfo()

  # view style
  def tickViewNormal(menuitem):
    global viewType, undoing

    if undoing:
      return

    if not GtickViewNormal.get_active() and not GtickViewPopout.get_active():
      undoing = True
      GtickViewNormal.set_active(True)
      undoing = False
      return

    if menuitem.get_active():
      viewType = viewType[:3] + 'N' + viewType[4:]
    else:
      viewType = viewType[:3] + '-' + viewType[4:]
    if not startup:
      findCreateImage()
    makelabelInfo()

  def tickViewPopout(menuitem):
    global viewType, undoing

    if undoing:
      return

    if not GtickViewNormal.get_active() and not GtickViewPopout.get_active():
      undoing = True
      GtickViewPopout.set_active(True)
      undoing = False
      return

    if menuitem.get_active():
      viewType = viewType[:4] + 'P' + viewType[5:]
    else:
      viewType = viewType[:4] + '-' + viewType[5:]
    if not startup:
      findCreateImage()
    makelabelInfo()

  #-----------------
  def tickMakeAnaglyph(menuitem):
    global formatcode
    if menuitem.get_active():
      formatcode = 'A'

  def tickMakeSidebyside(menuitem):
    global formatcode
    if menuitem.get_active():
      formatcode = 'S'

  def tickMakeCrossover(menuitem):
    global formatcode
    if menuitem.get_active():
      formatcode = 'C'

  def tickMakeNormal(menuitem):
    global stylecode
    if menuitem.get_active():
      stylecode = 'N'

  def tickMakePopout(menuitem):
    global stylecode
    if menuitem.get_active():
      stylecode = 'P'

  def tickMakeRetain(menuitem):
    global retain
    if menuitem.get_active():
      retain = True
    else:
      retain = False

  #-----------------------------------------------------------------------------
  def createOptions(x):
    global deleteOK

    # make most options insensitive
    GtickView2D.set_sensitive(x)
    #GtickView3D.set_sensitive(x)
    #GtickViewTriptych.set_sensitive(x)
    GtickViewAll.set_sensitive(x)

    GtickViewAnaglyph.set_sensitive(x)
    GtickViewSidebyside.set_sensitive(x)
    GtickViewCrossover.set_sensitive(x)
    GtickViewNormal.set_sensitive(x)
    GtickViewPopout.set_sensitive(x)

    GtickMakeAnaglyph.set_sensitive(x)
    GtickMakeSidebyside.set_sensitive(x)
    GtickMakeCrossover.set_sensitive(x)
    GtickMakeNormal.set_sensitive(x)
    GtickMakePopout.set_sensitive(x)
    GtickMakeRetain.set_sensitive(x)

    setOpenMenuEnabled(x)

  def handleEvent(button, buttonPressed): #7#
    global viewDim, pairlist, viewlist, viewind, state, deleteOK, stop_event, worker, myfile, myext, oldviewDim

    match state:
      case 'Selection':
        if buttonPressed == 'Right': # Queue pressed
          state = 'Queue'
          GbuttonLeft.set_label(_('Reset'))
          GbuttonRight.set_label(_('Create'))
          GbuttonLeft.set_sensitive(True)
          GbuttonRight.set_sensitive(True)
          GbuttonLeft.props.tooltip_text = tipReset
          GbuttonRight.props.tooltip_text = tipProcess

          createOptions(False)
          GbuttonDelete.set_sensitive(False); deleteOK = False
          if viewDim == '2D':
            oldviewDim = '2D'
            GtickViewTriptych.set_active(True)
          # *Formats* out-of-date as there is an error field at the end now
          # viewlist record ['DONEtestL', 'png', '2D', '8']
          # setlist record ['DONEtest', 'A', 'N', 'jpg']
          # pairlist record ['DONEtest', 'L', 'R', 'A', 'N', 'jpg', '8', '8']

          # put one filename for each set into setlist
          setlist = []
          for record in viewlist:
            if [record[0][:-1], formatcode, stylecode, record[1]] not in setlist:
              setlist.append([record[0][:-1], formatcode, stylecode, record[1]])

          # setlist record ['DONEtest', 'A', 'N', 'jpg']
          setlist = sorted(setlist)
          for record in setlist:
            makepairlist(record[0], record[1], record[2], record[3])
          setlist = []

          checkPairlist() # remove any which don't match format and size.

          labelInfoTitle.set_markup('<b>' +_('Queue') +'</b>')
          labelInfo.set_markup(infotext)

          # no valid pair in list to process
          if not any(rec[1] == '' for rec in pairlist):
            GbuttonRight.set_sensitive(False)

          makeViewlistQueue(); findNextImage('<')

      case 'Queue':
        if buttonPressed == 'Left': # Reset pressed
          state = 'Selection'
          GbuttonLeft.set_label(_('Reset'))
          GbuttonRight.set_label(_('Queue'))
          GbuttonLeft.set_sensitive(False)
          GbuttonRight.set_sensitive(True)
          GbuttonLeft.props.tooltip_text = tipReset
          GbuttonRight.props.tooltip_text = tipQueue

          createOptions(True)
          GbuttonDelete.set_sensitive(True); deleteOK = True

          labelInfoTitle.set_markup('<b>' + _(scope) +' ' +_('Selection') +'</b>')

          pairlist = []
          if oldviewDim == '2D':
            GtickView2D.set_active(True)
          makeViewlistSelection(); findViewImage()

        elif buttonPressed == 'Right': # Create pressed
          state = 'Create'
          GbuttonLeft.set_label(_('Stop'))
          GbuttonRight.set_label(_('Show All'))
          GbuttonLeft.set_sensitive(True)
          GbuttonRight.set_sensitive(False)
          GbuttonLeft.props.tooltip_text = tipStop
          GbuttonRight.props.tooltip_text = tipShowall

          createOptions(False)
          GbuttonDelete.set_sensitive(False); deleteOK = False

          labelInfoTitle.set_markup('<b>' +_('New 3D Images') +'</b>')
          labelInfo.set_markup(_('Creating...'))
          viewlist = []

          # Delete items with an error marker
          pairlist = [record for record in pairlist if record[1] == '']
          #OR pairlist[:] = [rec for rec in pairlist if rec[1] == '']

          stop_event = threading.Event()
          worker = threading.Thread(
            target=processPairlist,
            args=(stop_event, handleEvent, pairlist, myfold, workfold, findNextImage, labelInfo),
            daemon=True)
          worker.start()

      case 'Create':
        if buttonPressed == 'Left': # Stop pressed
          GbuttonLeft.set_sensitive(False)
          GbuttonRight.set_sensitive(False)

          stop_event.set()

          labelInfo.set_markup(_('Stopping...'))

        elif buttonPressed == 'Finished': # triggered by spawned process
          state = 'Finished'
          GbuttonLeft.set_label(_('Reset'))
          GbuttonRight.set_label(_('Show All'))
          GbuttonLeft.set_sensitive(False)
          GbuttonRight.set_sensitive(True)
          GbuttonLeft.props.tooltip_text = tipReset
          GbuttonRight.props.tooltip_text = tipShowall

          createOptions(False)
          GbuttonDelete.set_sensitive(True); deleteOK = True

      case 'Finished':
        if buttonPressed == 'Right': # Show All has been pressed
          state = 'Selection'
          GbuttonLeft.set_label(_('Reset'))
          GbuttonRight.set_label(_('Queue'))
          GbuttonLeft.props.tooltip_text = tipReset
          GbuttonRight.props.tooltip_text = tipQueue
          GbuttonLeft.set_sensitive(False)
          GbuttonRight.set_sensitive(True)

          createOptions(True)
          GbuttonDelete.set_sensitive(True); deleteOK = True

          labelInfoTitle.set_markup('<b>' + _(scope) +' ' +_('Selection') +'</b>')
          pairlist = []

          if oldviewDim == '2D':
            GtickView2D.set_active(True)

          makeViewlistSelection(); viewind = 0; findViewImage()

      case _:
          print(state, 'Invalid button', buttonPressed)

  def buttonDelete(button): # was (self, button)
    global viewind
    if len(viewlist) > 0:
      if os.path.isfile(myfold+viewlist[viewind][0]+'.'+viewlist[viewind][1]):
        showDelete()
      else:
        showInfo(_('Image does not exist'))
    else:
      showInfo(_('No 3D images to delete'))

  #-----------------
  # Dialog responses
  def fileResponse(dialog, response):
    global myfold, myfile, myext, scope, state
    if response != Gtk.ResponseType.ACCEPT:   # cancelled or closed
      return

    newfold, name = os.path.split(dialog.get_file().get_path())
    name, ext = os.path.splitext(name)

    if len(name) > 1 and name[-1] in okchar:
      stem = name[:-1]
    elif (len(name) > 4 and name[-4] in okchar and name[-3] in okchar
          and name[-2] in okformat and name[-1] in okstyle):
      stem = name[:-4]
    else:
      showInfo(_('Filename must follow the rules in the Help page called "Selecting photos to use"'))
      return

    myfold = newfold + '/'; myfile = stem; myext = ext[1:]
    #win.set_title(myfold + myfile + '*.' + myext)
    os.chdir(newfold)
    scope = 'File'

    win.set_title(myfile)
    makeViewlistSelection(); viewind = 0; findViewImage()
    state = 'Queue'; GbuttonLeft.activate() # to switch state to Selection

  def folderResponse(dialog, response):
    global myfold, myfile, myext, scope, state
    if response != Gtk.ResponseType.ACCEPT:
      return

    myfold = dialog.get_file().get_path() + '/'
    myfile = ''; myext = ''
    os.chdir(myfold)
    scope = 'Folder'

    win.set_title(myfold)
    makeViewlistSelection(); viewind = 0; findViewImage()

    state = 'Queue'; GbuttonLeft.activate() # to switch state to Selection

  #-----------------
  # Dialogs (kept in variables so they aren't garbage collected)
  fileChooser = Gtk.FileChooserNative.new(
    title=_('Select any file from a set of images'),
    parent=win, action=Gtk.FileChooserAction.OPEN)
  fileChooser.connect('response', fileResponse)
  f = Gtk.FileFilter()
  f.set_name(_('Image files'))
  for mime in ('image/jpeg', 'image/tiff', 'image/png'):
    f.add_mime_type(mime)
  fileChooser.add_filter(f)

  folderChooser = Gtk.FileChooserNative.new(
    title=_('Select the Folder where the images are'),
    parent=win, action=Gtk.FileChooserAction.SELECT_FOLDER)
  folderChooser.connect('response', folderResponse)

  #=============================================================================
  # notebook
  def add_help_page(notebook, text, tab_name, image=None):
    label = Gtk.Label(label=text)
    label.set_xalign(0)
    label.set_yalign(0)
    label.set_wrap(True)
    label.set_margin_start(5)
    label.set_margin_end(5)
    label.set_margin_top(5)
    label.set_margin_bottom(5)
    
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
    box.append(label)    

    if image:                                   # picture goes below the text
      picture = Gtk.Picture.new_for_filename(image)
      picture.set_can_shrink(True)              # scales down to the window width
      picture.set_content_fit(Gtk.ContentFit.CONTAIN)
      picture.set_size_request(-1, 300)         # stops it collapsing; adjust to taste
      picture.set_margin_start(5)
      picture.set_margin_end(5)
      picture.set_margin_bottom(5)
      box.append(picture)

    page = Gtk.ScrolledWindow()
    page.set_policy(Gtk.PolicyType.NEVER, Gtk.PolicyType.ALWAYS) # whether to show scrollbars
    page.set_child(box)

    notebook.append_page(page)
    notebook.set_tab_label_text(page, _(tab_name))

    return page
    
  notebook = Gtk.Notebook()
  #notebook.set_tab_pos(Gtk.PositionType.LEFT) #defaults to top
  page0 = add_help_page(notebook, helpPage[0], _('Basics'), programfold + diagramfile)
  page1 = add_help_page(notebook, helpPage[1], _('Suitable original photos'))
  page2 = add_help_page(notebook, helpPage[2], _('Selecting photos to use'))
  page3 = add_help_page(notebook, helpPage[3], _('3D image options'))
  page4 = add_help_page(notebook, helpPage[4], _('Create'))
  page5 = add_help_page(notebook, helpPage[5], _('View'))
  
  # BOXES-----------------------------------------------------------------------
  #separatorView = Gtk.Separator()
  separatorProcess = Gtk.Separator(); separatorInfo = Gtk.Separator()
  separatorDisplay = Gtk.Separator(orientation=Gtk.Orientation.VERTICAL)

  for i in (separatorProcess, separatorInfo, separatorDisplay): #separatorView,
    i.set_margin_bottom(10) #i.set_margin_top(0)
  separatorDisplay.set_margin_end(10)

  # Process boxes and images
  boxWindow = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
  boxOptions = Gtk.Box(orientation=Gtk.Orientation.VERTICAL) #>
  boxDisplay = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)

  boxView = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
  boxViewT = Gtk.CenterBox()
  boxViewT3 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
  boxViewButton = Gtk.CenterBox()

  boxProcess = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
  boxProcessT = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
  boxProcessL = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
  boxProcessR = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
  #boxProcessButton = Gtk.CenterBox()
  boxProcessButton = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)

  # put boxes within boxes
  win.set_child(boxWindow) # Horizontal box to window
  boxWindow.append(boxOptions) # Put vert box in that box
  boxWindow.append(boxDisplay)
  boxOptions.append(boxView)

  labelView = Gtk.Label.new(); labelView.set_markup('<b>' +_('View') +'</b>')
  boxView.append(labelView)

  labelDimensions = Gtk.Label.new(); labelDimensions.set_markup('<b>' +_('Dimensions') +'</b>')
  boxView.append(labelDimensions)

  boxView.append(boxViewT)
  labelViewtype = Gtk.Label.new(); labelViewtype.set_markup('<b>' +_('3D Image Types') +'</b>')
  boxView.append(labelViewtype)

  boxOptions.append(boxProcess)
  boxProcess.append(separatorProcess)
  labelProcess = Gtk.Label.new(); labelProcess.set_markup('<b>' +_('Create') +'</b>')
  boxProcess.append(labelProcess)
  boxProcess.append(boxProcessT)
  boxProcessT.append(boxProcessL)

  labelRetain = Gtk.Label.new(); labelRetain.set_markup('<b>' +_('Aligned 2D Images') +'</b>')
  boxProcess.append(labelRetain)
  GtickMakeRetain = Gtk.CheckButton(label=_('Save')); GtickMakeRetain.props.tooltip_text = tipRetain
  boxProcess.append(GtickMakeRetain)

  boxProcess.append(boxProcessButton)

  labelFormat = Gtk.Label.new(); labelFormat.set_markup('<b>' +_('Format') +'</b>')
  labelFormat.props.xalign = 0
  boxProcessL.append(labelFormat)
  boxProcessT.append(boxProcessR)

  labelStyle = Gtk.Label.new(); labelStyle.set_markup('<b>' +_('Style') +'</b>')
  labelStyle.props.xalign = 0
  boxProcessR.append(labelStyle)

  boxInfo = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
  boxOptions.append(boxInfo)
  boxInfo.append(separatorInfo)

  labelInfoTitle = Gtk.Label.new(); boxInfo.append(labelInfoTitle)

  # This is the list of files
  labelInfoScroll = Gtk.ScrolledWindow()
  labelInfoScroll.set_policy(Gtk.PolicyType.AUTOMATIC, Gtk.PolicyType.AUTOMATIC)
  boxInfo.append(labelInfoScroll)

  labelInfoScroll.props.vexpand = True
  labelInfoScroll.props.valign = Gtk.Align.FILL

  labelInfo = Gtk.Label.new(_('(None)'))
  labelInfoScroll.set_child(labelInfo)

  labelInfo.props.valign = Gtk.Align.START
  labelInfo.props.halign = Gtk.Align.START

  # display---------------------------------------------------------------------
  boxPrev = Gtk.CenterBox(orientation=Gtk.Orientation.VERTICAL)
  boxImages = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
  boxOuter1 = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
  boxImagesLR = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
  boxOuterL = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
  boxOuterR = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
  boxNext = Gtk.CenterBox(orientation=Gtk.Orientation.VERTICAL)
  boxLabelImage1 = Gtk.Box(); boxLabelImageL = Gtk.Box(); boxLabelImageR = Gtk.Box()
  boxImage1 = Gtk.Box(); boxImageL = Gtk.Box(); boxImageR = Gtk.Box()

  labelImage1 = Gtk.Label.new(); labelImageL = Gtk.Label.new(); labelImageR = Gtk.Label.new()
  boxLabelImage1.props.halign = Gtk.Align.CENTER; boxLabelImageL.props.halign = Gtk.Align.CENTER; boxLabelImageR.props.halign = Gtk.Align.CENTER
  image1 = Gtk.Picture(); imageL = Gtk.Picture(); imageR = Gtk.Picture()

  boxDisplay.append(separatorDisplay)
  boxDisplay.append(boxPrev)
  boxDisplay.append(boxImages)
  boxImages.append(boxOuter1)
  boxImages.append(boxImagesLR)
  boxImagesLR.append(boxOuterL); boxImagesLR.append(boxOuterR)
  boxOuter1.append(boxLabelImage1); boxOuterL.append(boxLabelImageL); boxOuterR.append(boxLabelImageR)
  boxOuter1.append(boxImage1); boxOuterL.append(boxImageL); boxOuterR.append(boxImageR)
  boxLabelImage1.append(labelImage1); boxLabelImageL.append(labelImageL); boxLabelImageR.append(labelImageR)
  boxImage1.append(image1); boxImageL.append(imageL); boxImageR.append(imageR)
  boxDisplay.append(boxNext)

  # margins---------------------------------------------------------------------
  for i in (boxView,  boxProcess,  boxInfo, boxImages):
    i.set_margin_start(10); i.set_margin_end(10); i.set_margin_top(10)
  boxImages.set_margin_bottom(10)
  boxImagesLR.set_margin_top(5)
  boxOuterR.set_margin_start(12) # separate the L and R images with a white border

  # buttons---------------------------------------------------------------------
  # Process
  GtickView2D = Gtk.CheckButton(label=_('2D')); GtickView2D.props.tooltip_text = tip2D
  GtickViewTriptych = Gtk.CheckButton(label=_('Triptych')); GtickViewTriptych.props.tooltip_text = tipTriptych
  GtickView3D = Gtk.CheckButton(label=_('3D')); GtickView3D.props.tooltip_text = tip3D
  GtickViewAll = Gtk.CheckButton(label=_('All')); GtickViewAll.props.tooltip_text = tipAll

  GtickViewAnaglyph = Gtk.CheckButton(label=_('Anaglyph')); GtickViewAnaglyph.props.tooltip_text = tipAnaglyph
  GtickViewSidebyside = Gtk.CheckButton(label=_('Side-by-Side')); GtickViewSidebyside.props.tooltip_text = tipSidebyside
  GtickViewCrossover = Gtk.CheckButton(label=_('Crossover')); GtickViewCrossover.props.tooltip_text = tipCrossover
  GtickViewNormal = Gtk.CheckButton(label=_('Normal')); GtickViewNormal.props.tooltip_text = tipNormal
  GtickViewPopout = Gtk.CheckButton(label=_('Popout')); GtickViewPopout.props.tooltip_text = tipPopout

  GtickMakeAnaglyph = Gtk.CheckButton(label=_('Anaglyph')); GtickMakeAnaglyph.props.tooltip_text = tipAnaglyph
  GtickMakeSidebyside = Gtk.CheckButton(label=_('Side-by-Side')); GtickMakeSidebyside.props.tooltip_text = tipSidebyside
  GtickMakeCrossover = Gtk.CheckButton(label=_('Crossover')); GtickMakeCrossover.props.tooltip_text = tipCrossover
  GtickMakeNormal = Gtk.CheckButton(label=_('Normal')); GtickMakeNormal.props.tooltip_text = tipNormal
  GtickMakePopout = Gtk.CheckButton(label=_('Popout')); GtickMakePopout.props.tooltip_text = tipPopout

  GbuttonDelete = Gtk.Button(label=_('Delete')); GbuttonDelete.props.width_request = 100
  GbuttonDelete.props.tooltip_text = tipDelete

  GbuttonLeft = Gtk.Button(label=_('Reset'))
  GbuttonLeft.props.width_request = 100
  GbuttonLeft.props.tooltip_text = tipReset

  GbuttonRight = Gtk.Button(label=_('Queue'))
  GbuttonRight.props.width_request = 100
  GbuttonRight.props.tooltip_text = tipQueue

  GbuttonPrev = Gtk.Button(); GbuttonPrev.set_icon_name('go-previous-symbolic-symbolic'); GbuttonPrev.props.tooltip_text = tipPrev
  GbuttonNext = Gtk.Button(); GbuttonNext.set_icon_name('go-next-symbolic-symbolic'); GbuttonNext.props.tooltip_text = tipNext; GbuttonNext.props.valign = Gtk.Align.CENTER

  boxViewButton.set_center_widget(GbuttonDelete)

  boxProcessButton.append(GbuttonLeft)
  boxProcessButton.append(GbuttonRight)
  #boxProcessButton.set_center_widget(GbuttonRight)

  boxViewT3.append(GtickViewTriptych)
  boxViewT3.append(GtickView3D)

  boxViewT.set_start_widget(GtickView2D)
  boxViewT.set_center_widget(boxViewT3)
  boxViewT.set_end_widget(GtickViewAll)

  boxViewType= Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL)
  boxViewTypeL = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
  boxViewTypeR = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)

  boxView.append(boxViewType)
  boxViewType.append(boxViewTypeL)
  boxViewType.append(boxViewTypeR)

  boxViewTypeL.append(GtickViewAnaglyph)
  boxViewTypeL.append(GtickViewSidebyside)
  boxViewTypeL.append(GtickViewCrossover)
  boxViewTypeR.append(GtickViewNormal)
  boxViewTypeR.append(GtickViewPopout)
  boxView.append(boxViewButton)

  boxProcessL.append(GtickMakeAnaglyph)
  boxProcessL.append(GtickMakeSidebyside)
  boxProcessL.append(GtickMakeCrossover)
  boxProcessR.append(GtickMakeNormal)
  boxProcessR.append(GtickMakePopout)

  boxPrev.set_center_widget(GbuttonPrev)
  boxNext.set_center_widget(GbuttonNext)

  # connect
  GtickViewAll.connect('toggled', tickViewAll)
  GtickView2D.connect('toggled', tickView2D)
  GtickView3D.connect('toggled', tickView3D)
  GtickViewTriptych.connect('toggled', tickViewTriptych)

  GtickViewAnaglyph.connect('toggled', tickViewAnaglyph)
  GtickViewSidebyside.connect('toggled', tickViewSidebyside)
  GtickViewCrossover.connect('toggled', tickViewCrossover)
  GtickViewNormal.connect('toggled', tickViewNormal)
  GtickViewPopout.connect('toggled', tickViewPopout)

  GtickMakeAnaglyph.connect('toggled', tickMakeAnaglyph)
  GtickMakeSidebyside.connect('toggled', tickMakeSidebyside)
  GtickMakeCrossover.connect('toggled', tickMakeCrossover)
  GtickMakeNormal.connect('toggled', tickMakeNormal)
  GtickMakePopout.connect('toggled', tickMakePopout)

  GbuttonPrev.connect('clicked', buttonPrev)
  GbuttonNext.connect('clicked', buttonNext)
  GbuttonDelete.connect('clicked', buttonDelete)

  GbuttonLeft.connect('clicked', handleEvent, 'Left')
  GbuttonRight.connect('clicked', handleEvent, 'Right')

  GtickMakeRetain.connect('toggled', tickMakeRetain)

  # group
  GtickView2D.set_group(GtickViewAll)
  GtickView3D.set_group(GtickViewAll)
  GtickViewTriptych.set_group(GtickViewAll)
  GtickMakeSidebyside.set_group(GtickMakeAnaglyph)
  GtickMakeCrossover.set_group(GtickMakeAnaglyph)
  GtickMakePopout.set_group(GtickMakeNormal)

  #-----------------

  # Open menu: (label, action name, handler)
  openItems = (
    (_('Folder'), 'menuitemFolder', lambda *a: folderChooser.show()),
    (_('File'),   'menuitemFile',   lambda *a: fileChooser.show())
  )
    #(_('Quit'),   'menuitemQuit',   on_menu_quit),

  menu1 = Gio.Menu.new()
  for label, name, handler in openItems:
    menu1.append(label, f'win.{name}')
    action = Gio.SimpleAction.new(name, None)
    action.connect('activate', handler)
    win.add_action(action)

  popover1 = Gtk.PopoverMenu()
  popover1.set_menu_model(menu1)

  menuOpen = Gtk.MenuButton(label=_('Open'))
  menuOpen.props.tooltip_text = tipOpen
  menuOpen.props.width_request = 85
  menuOpen.set_popover(popover1)
  win.header.pack_start(menuOpen)

  def setOpenMenuEnabled(enabled):
    for name in ('menuitemFolder', 'menuitemFile'):
      win.lookup_action(name).set_enabled(enabled)

  #-----------------------------------------------------------------------------
  # main stripey menu
  menu2 = Gio.Menu.new()
  menu2.append(_('Save Settings'), 'win.menuitemSettings')
  menu2.append(_('Internet Forum'), 'win.menuitemForum')
  #menu2.append(_('Improve a Translation on Crowdin'), 'win.menuitelocalefold')
  menu2.append(_('Help'), 'win.menuitemHelp')
  menu2.append(_('About Popout3D'), 'win.menuitemAbout')

  # Process Main menu menuStripey style
  # Process a popover
  popover2 = Gtk.PopoverMenu()
  popover2.set_menu_model(menu2)

  # Process a menu button
  menuStripey = Gtk.MenuButton(); menuStripey.props.tooltip_text = tipStripey
  menuStripey.set_popover(popover2)
  menuStripey.set_icon_name('open-menu-symbolic')
  win.header.pack_end(menuStripey)

  # add actions to main stripey menu options
  # settings
  action = Gio.SimpleAction.new('menuitemSettings')
  action.connect('activate', showSettings)
  win.add_action(action)

  # help
  action = Gio.SimpleAction.new('menuitemHelp')
  action.connect('activate', showHelp)
  win.add_action(action)

  # about
  action = Gio.SimpleAction.new('menuitemAbout')
  action.connect('activate', showAbout)
  win.add_action(action)

  # Forum
  action = Gio.SimpleAction.new('menuitemForum')
  action.connect('activate', showForum)
  win.add_action(action)

  #-----------------------------------------------------------------------------
  readSettings()

  if scope == 'Folder':
    win.set_title(myfold)
  else:
    win.set_title(myfold + myfile + '*.' + myext)

  startup = True
  if viewDim == '2D':
    GtickView2D.set_active(True)
  elif viewDim == '3D':
    GtickView3D.set_active(True)
  elif viewDim == 'Triptych':
    GtickViewTriptych.set_active(True)
  else: # All
    GtickViewAll.set_active(True)

  if 'A' in viewType:
    GtickViewAnaglyph.set_active(True)

  if 'S' in viewType:
    GtickViewSidebyside.set_active(True)

  if 'C' in viewType:
    GtickViewCrossover.set_active(True)

  if 'N' in viewType:
    GtickViewNormal.set_active(True)

  if 'P' in viewType:
    GtickViewPopout.set_active(True)

  if formatcode == 'S': # Side-by-Side
    GtickMakeSidebyside.set_active(True)
  elif formatcode == 'C': # Crossover
    GtickMakeCrossover.set_active(True)
  else:
    GtickMakeAnaglyph.set_active(True)

  if stylecode == 'P': # Popout
    GtickMakePopout.set_active(True)
  else: # Normal
    GtickMakeNormal.set_active(True)

  if retain: # 43
    GtickMakeRetain.set_active(True)
  else:
    GtickMakeRetain.set_active(False)

  GbuttonLeft.set_sensitive(False)
  GbuttonDelete.set_sensitive(True); deleteOK = True

  startup = False

  if firstrun:
    message = Gtk.MessageDialog(title = _('How to use Popout3D'), text = helpPage[0])
    message.set_modal(True); message.set_transient_for(win)
    message.add_buttons(_('OK'), Gtk.ResponseType.OK)
    response = message.connect('response', askInfo) #parameter
    message.present()

  makeViewlistSelection()
  findViewImage()
  labelInfoTitle.set_markup('<b>' + _(scope) +' ' +_('Selection') +'</b>')

def main():
    app = Gtk.Application(application_id='com.github.PopoutApps.popout3d')
    app.connect('activate', on_activate)
    app.run(sys.argv)

if __name__ == '__main__':
  main()
