#!/usr/bin/bash
:<<'COMMENTS'
Script downloads mp4 files using the contents of urls.txt
 - urls.txt should be pulled from x_ra
 - static_useragent.txt is a text file that includes a list of valid user agents
COMMENTS

# Font colors
red=$(tput setaf 1)
green=$(tput setaf 2)
yellow=$(tput setaf 3)
normal=$(tput setaf 9)


unset random_number
random_number=$(shuf -i 1-5 -n 1) # Only gather a small subset from urls.txt
urls_file="$HOME/test_code/test_dir/urls.txt"
agents_file="$HOME/static/static_useragent.txt"

if [ ! -f "${urls_file}" ]; then
    printf "URLS text file not found...exit 101\n"
    exit 101
fi

# Do not pull all urls in the text file, just grab a random subset
mapfile -t ar_urls < <(shuf -n "${random_number}" "${urls_file}")
loop_count=0

if [ -z "${ar_urls[0]}" ]; then 
    printf "Unable to find target urls...exit(102)\n"
    exit 102
fi

# For each URL, set random useragent, before pulling information from URL
for url in "${ar_urls[@]}"
do
    if [ -f "${agents_file}" ]; then
        mapfile -t ar_agents < <(cat ${agents_file})
    else
        agents_file=""
    fi

    if [ ! -z "${url}" ]; then
       unset dts
       unset target_url
       unset useragent
       unset agent_number

       dts=$(date +"%Y%m%d_%H%M%s")
       random_agent=$(shuf -i 1-10 -n 1)
       useragent="${ar_agents[$random_agent]}"
       loop_count=$((loop_count + 1))
       printf "\n"
       printf "\n${yellow}Processing url (%s/%s)${normal}" "${loop_count}" "${#ar_urls[@]}"

       if [ -z "${useragent}" ]; then
           wget_cmd="wget --quiet --random-wait -O index.html ${url}"
           useragent="null"
           wget_cmd_var=1
       else
           wget_args=(
               --quiet
               --timeout=3
               --user-agent="${useragent}" 
               -O index.html
               "${url}")
           wget_cmd_var=2
       fi 

       printf "\nDEBUG.00 >>> useragent -> [ ${useragent} ]\n"
       printf "\nDEBUG.01>>> wget_cmd_var -> [ %s ]" "${wget_cmd_var}"
       if [ "${wget_cmd_var}" == 1 ]; then
           ${wget_cmd}
       else
           wget "${wget_args[@]}"
       fi

       target_url=$(grep --color=NEVER -Po '(?<=source src="https://).*?(?=")' index.html)
       if [ ! -z "${target_url}" ]; then
           printf "\nDEBUG.02>>>\n\t - url: [ %s ]\n\t - target: (%s)" "${url}" "${target_url}"
           if wget --quiet --random-wait -O "${dts}.mp4" "${target_url}"; then
               rm -f index.html
               printf "\n${green}Success${normal}"
           fi
       else
           printf "\nDEBUG.03>>>\n\t - url: (%s)\n\t - target: (%s)" "${url}" "${target_url}"
           mv -v index.html ${dts}_unprocessed.index.html
           printf "\n${red}unable to set target_url\n- Review index file (%s)${normal}" "${dts}_unprocessed.index.html"
       fi
    else
        printf "\nUnable to get URL from array...exit 104"
        exit 104
    fi
done
printf "\n${green}"
printf "%.s-" {1..50}
printf "\nAll actions completed for $(basename $0)"
printf "\n${normal}"
    
