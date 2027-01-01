#!/bin/bash
# brew install Pillow

clip_art_directory='source_disks';
png_directory='destination_images';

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
      mkdir -p "$destination_dirpath";
      python3 atr_ps_extract.py "$clip_art_directory/$diskname.$extension" list |\
      while read filename
      do

        destination_filename="${filename//\//-}.png";
        destination_fullpath="$destination_dirpath$destination_filename";

        if [ ! -f "$destination_fullpath" ]; then

          python3 atr_ps_extract.py "$clip_art_directory/$diskname.$extension" "$extract_type" "$filename";

          if [ -f "$destination_filename"  ]; then

            image_details=$(identify "$destination_filename"| cut -f 3 -d' ');
            image_w=$(echo $image_details | cut -d'x' -f 1);
            image_h=$(echo $image_details | cut -d'x' -f 2);

            if [[ $image_w =~ ^[0-9]+$ && $image_h =~ ^[0-9]+$ ]]; then
              if (( $image_w == 88 && $image_h == 52 )); then
                mv -f "$destination_filename" "$destination_fullpath";
              else
                rm -f "$destination_filename";
              fi
            else
              rm -f "$destination_filename";
            fi

          fi

        else
          rm -f "$destination_filename";
        fi

      done

    fi

  done
