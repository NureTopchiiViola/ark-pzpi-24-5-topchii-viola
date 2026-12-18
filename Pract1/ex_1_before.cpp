#include <iostream>
#include "user_service.h"
#include <string>

void logUser(std::string n,int age){
if(age<0){std::cout<<"err\n";return;}
std::cout<<n<<" "<<age<<std::endl;}
