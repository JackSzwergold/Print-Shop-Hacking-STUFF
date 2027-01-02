#!/bin/bash

clip_art_directory='zzzz_workspace/source_disks';
png_directory='zzzz_workspace/destination_images';

find -E "./$clip_art_directory/" -type f -iregex '.*\.(ATR|ATX)$' |\
  while read disk_path
  do

    # PATH_SANS_extension="${disk_path%.*}"
    # Parse the directory name, extension & filename.
    if [ -f "${disk_path}"  ]; then
      source_dirname=$(dirname "${disk_path}");
      source_basename=$(basename "${disk_path}");
    fi

    if [ ! -z "${source_basename}"  ]; then
      diskname="${source_basename%.*}";
      extension="${source_basename##*.}";

      destination_dirpath="$png_directory/$diskname/";

      extract_type='extract-png';

      python3 atr_ps_extract.py "$clip_art_directory/$diskname.$extension" list |\

      while read filename
      do

        source_png="${filename//\//-}.png";
        destination_png_fullpath="$destination_dirpath$source_png";

        if [ ! -f "$destination_png_fullpath" ]; then

          python3 atr_ps_extract.py "$clip_art_directory/$diskname.$extension" "$extract_type" "$filename";

          if [ -f "$source_png"  ]; then

            image_details=$(identify "$source_png"| cut -f 3 -d' ');
            image_w=$(echo $image_details | cut -d'x' -f 1);
            image_h=$(echo $image_details | cut -d'x' -f 2);

            if [[ $image_w =~ ^[0-9]+$ && $image_h =~ ^[0-9]+$ ]]; then
              if (( $image_w == 88 && $image_h == 52 )); then
                mkdir -p "$destination_dirpath";
                # mv -f "$source_png" "$destination_png_fullpath";
                magick "$source_png" -sample 100%x200% "$destination_png_fullpath";
                if [ -f "$destination_png_fullpath" ]; then
                  rm -f "$source_png";
                fi
              else
                rm -f "$source_png";
              fi
            else
              rm -f "$source_png";
            fi

          fi

        else
          rm -f "$source_png";
        fi

      done

    fi

  done
