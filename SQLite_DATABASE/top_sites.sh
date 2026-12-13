#!/bin/bash


func_db_top_sites(){
    printf "${FUNCNAME[0]}()\n"
    ar_dblist="$HOME/.config"
    IFS=$'\n'
    for db_name in $(find ${ar_dblist} -type f -name "Top Sites")
    do
        printf "\tDB Location -> %s\n" "${db_name}"
	    sqlite3 "${db_name}" "select * from top_sites order by url_rank DESC" 2>/dev/null
        sleep 3
    done
}


# main
func_db_top_sites
